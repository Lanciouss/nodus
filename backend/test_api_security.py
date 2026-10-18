import http.client
import json
import socket
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import api


class SecurityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.web = self.base / "web"
        self.web.mkdir()
        (self.web / "index.html").write_text("normal app")
        self.secret = self.base / "operator-only.txt"
        self.secret.write_text("DUMMY_NOT_FOR_PUBLICATION")
        self.root_patch = patch.object(api, "WEB_ROOT", self.web)
        self.root_patch.start()
        self.state = api.ApiState(self.base / "state" / "state.json")
        self.pairing = self.state.pair(self.state.issue_pair_code())
        self.server = api.ApiServer(("127.0.0.1", 0), object(), self.state, max_workers=2, request_timeout=.5)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(2)
        self.root_patch.stop()
        self.temp.cleanup()

    def get(self, path):
        connection = http.client.HTTPConnection(*self.server.server_address, timeout=2)
        connection.request("GET", path)
        response = connection.getresponse()
        result = response.status, dict(response.getheaders()), response.read()
        connection.close()
        return result

    def partial_post(self, path, declared, body, token=True):
        connection = socket.create_connection(self.server.server_address, timeout=2)
        authorization = "Authorization: Bearer " + self.pairing["token"] + "\r\n" if token else ""
        connection.sendall(("POST " + path + " HTTP/1.0\r\n" + authorization +
                            "Content-Type: application/json\r\nContent-Length: " + str(declared) +
                            "\r\n\r\n").encode() + body)
        return connection

    def test_normal_routes_and_protection_headers(self):
        (self.web / "settings.html").write_text("settings")
        for path in ("/", "/settings", "/v1/health", "/missing.html"):
            status, headers, body = self.get(path)
            self.assertEqual(headers["X-Frame-Options"], "DENY")
            self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
            self.assertIn("frame-src 'none'", headers["Content-Security-Policy"])
            self.assertIn("form-action 'self'", headers["Content-Security-Policy"])
            self.assertEqual(headers["Referrer-Policy"], "no-referrer")
            self.assertIn("camera=()", headers["Permissions-Policy"])
            self.assertNotIn(b"DUMMY_NOT_FOR_PUBLICATION", body)
            self.assertEqual(status, 404 if path == "/missing.html" else 200)

    def test_directory_index_cannot_follow_outside_symlink(self):
        (self.web / "folder").mkdir()
        (self.web / "folder" / "index.html").symlink_to(self.secret)
        status, _, body = self.get("/folder/")
        self.assertEqual(status, 404)
        self.assertNotIn(self.secret.read_bytes(), body)

    def test_extensionless_fallback_cannot_follow_outside_symlink(self):
        (self.web / "route.html").symlink_to(self.secret)
        status, _, body = self.get("/route")
        self.assertEqual(status, 404)
        self.assertNotIn(self.secret.read_bytes(), body)

    def test_parent_symlink_and_encoded_traversal_are_rejected(self):
        outside = self.base / "outside"
        outside.mkdir()
        (outside / "file.html").write_bytes(self.secret.read_bytes())
        (self.web / "linked").symlink_to(outside)
        for path in ("/linked/file.html", "/%2e%2e/operator-only.txt"):
            status, _, body = self.get(path)
            self.assertEqual(status, 404)
            self.assertNotIn(self.secret.read_bytes(), body)

    def test_partial_authenticated_body_does_not_block_operator(self):
        entered = threading.Event()
        finished = threading.Event()
        self.server.request_timeout = 2
        operator = api.ApiState(self.state.path)
        def issue():
            operator.issue_pair_code()
            finished.set()
        worker = threading.Thread(target=issue, daemon=True)
        original = api.ApiHandler.read_json
        def observed(handler):
            entered.set()
            return original(handler)
        with patch.object(api.ApiHandler, "read_json", observed):
            connection = self.partial_post("/v1/unpair", 2, b"{")
            try:
                self.assertTrue(entered.wait(1))
                worker.start()
                self.assertTrue(finished.wait(.2), "Operator was blocked by the partial request")
                acquired = self.state.lock.acquire(timeout=.1)
                self.assertTrue(acquired)
                if acquired:
                    self.state.lock.release()
            finally:
                connection.shutdown(socket.SHUT_WR)
                connection.recv(4096)
                connection.close()
                if worker.ident is not None:
                    worker.join(2)

    def test_revocation_during_body_receive_is_checked_before_mutation(self):
        entered = threading.Event()
        original = api.ApiHandler.read_json
        def observed(handler):
            entered.set()
            return original(handler)
        body = json.dumps({"deviceId": "server", "action": "wake", "params": {}}).encode()
        with patch.object(api.ApiHandler, "read_json", observed):
            connection = self.partial_post("/v1/operations/prepare", len(body), body[:-1])
            try:
                self.assertTrue(entered.wait(1))
                with self.state.transaction():
                    del self.state.value["tokens"][self.pairing["tokenId"]]
                    self.state.save()
                connection.sendall(body[-1:])
                response = http.client.HTTPResponse(connection)
                response.begin()
                self.assertEqual(response.status, 401)
                response.read()
            finally:
                connection.close()

    def test_incomplete_body_is_rejected_without_revoking_pairing(self):
        connection = self.partial_post("/v1/unpair", 5, b"{}")
        try:
            connection.shutdown(socket.SHUT_WR)
            response = http.client.HTTPResponse(connection)
            response.begin()
            self.assertEqual(response.status, 400)
            response.read()
            with self.state.transaction():
                self.assertEqual(self.state.authenticate("Bearer " + self.pairing["token"]), self.pairing["tokenId"])
        finally:
            connection.close()

    def test_body_receive_deadline(self):
        connection = self.partial_post("/v1/pair", 2, b"{", token=False)
        try:
            response = http.client.HTTPResponse(connection)
            response.begin()
            self.assertEqual(response.status, 408)
            self.assertIn(b"request_timeout", response.read())
        finally:
            connection.close()

    def test_trickled_body_has_a_total_receive_deadline(self):
        connection = self.partial_post("/v1/pair", 16, b"{", token=False)
        try:
            for _ in range(4):
                time.sleep(.09)
                connection.sendall(b" ")
            connection.settimeout(.25)
            response = http.client.HTTPResponse(connection)
            response.begin()
            self.assertEqual(response.status, 408)
            response.read()
        finally:
            connection.close()

    def test_trickled_headers_have_a_total_receive_deadline(self):
        connection = socket.create_connection(self.server.server_address, timeout=2)
        try:
            connection.sendall(b"POST /v1/pair HTTP/1.0\r\nX-Test: ")
            for _ in range(4):
                time.sleep(.09)
                connection.sendall(b"x")
            connection.settimeout(.25)
            response = http.client.HTTPResponse(connection)
            response.begin()
            self.assertEqual(response.status, 408)
            response.read()
        finally:
            connection.close()

    def test_worker_admission_is_bounded_and_recovers(self):
        entered = threading.Condition()
        count = 0
        original = api.ApiHandler.read_json
        def observed(handler):
            nonlocal count
            with entered:
                count += 1
                entered.notify_all()
            return original(handler)
        with patch.object(api.ApiHandler, "read_json", observed):
            connections = []
            try:
                for _ in range(2):
                    connections.append(self.partial_post("/v1/pair", 2, b"{", token=False))
                with entered:
                    self.assertTrue(entered.wait_for(lambda: count == 2, timeout=1))
                status, headers, body = self.get("/v1/health")
                self.assertEqual(status, 503)
                self.assertEqual(headers["Retry-After"], "1")
                self.assertIn(b"busy", body)
            finally:
                for connection in connections:
                    connection.shutdown(socket.SHUT_WR)
                    connection.recv(4096)
                    connection.close()
        deadline = time.monotonic() + 1
        while True:
            status = self.get("/v1/health")[0]
            if status == 200 or time.monotonic() >= deadline:
                break
            time.sleep(.01)
        self.assertEqual(status, 200)


if __name__ == "__main__":
    unittest.main()
