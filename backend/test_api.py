import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from api import ApiError, ApiServer, ApiState


class FakeAdapter:
    def __init__(self):
        self.calls = []
        self.raise_after_write = False

    def list_devices(self):
        return [{"id": "node1", "hostname": "test", "kind": "controller"}]

    def get_device(self, device_id):
        if device_id != "node1":
            raise ApiError(404, "unknown_device", "Unknown device")
        return {"id": device_id, "reachability": "reachable"}

    def prepare(self, device_id, action, params):
        self.get_device(device_id)
        if action != "shutdown" or params:
            raise ApiError(400, "unsupported", "Unsupported")
        return "Shut down node1 after warning?"

    def execute(self, device_id, action, params):
        self.prepare(device_id, action, params)
        self.calls.append((device_id, action))
        if self.raise_after_write:
            raise TimeoutError("Response lost after write")
        return {"outcome": "requested", "key": "manual-test"}


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.state = ApiState(Path(self.tmp.name) / "state.json")
        self.adapter = FakeAdapter()
        self.server = ApiServer(("127.0.0.1", 0), self.adapter, self.state)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.tmp.cleanup()

    def call(self, path, body=None, token=None):
        headers = {}
        if body is not None:
            headers["Content-Type"] = "application/json"
        if token:
            headers["Authorization"] = f"Bearer {token}"
        request = Request(self.url + path, data=json.dumps(body).encode() if body is not None else None, headers=headers)
        try:
            with urlopen(request, timeout=2) as response:
                return response.status, json.load(response)
        except HTTPError as response:
            with response:
                return response.code, json.load(response)

    def pair(self):
        code = self.state.issue_pair_code()
        status, result = self.call("/v1/pair", {"code": code})
        self.assertEqual(status, 200)
        return result["token"]

    def test_empty_pairing_and_one_time_code(self):
        self.assertEqual(self.call("/v1/health"), (200, {"apiVersion": 1}))
        self.assertEqual(self.call("/v1/devices")[0], 401)
        code = self.state.issue_pair_code()
        self.assertEqual(self.call("/v1/pair", {"code": code})[0], 200)
        self.assertEqual(self.call("/v1/pair", {"code": code})[0], 403)

    def test_pairing_issued_and_revoked_by_another_process(self):
        admin = ApiState(self.state.path)
        code = admin.issue_pair_code()
        status, pairing = self.call("/v1/pair", {"code": code})
        self.assertEqual(status, 200)
        self.assertEqual(self.call("/v1/devices", token=pairing["token"])[0], 200)
        with admin.transaction():
            del admin.value["tokens"][pairing["tokenId"]]
            admin.save()
        self.assertEqual(self.call("/v1/devices", token=pairing["token"])[0], 401)

    def test_phone_can_revoke_its_own_pairing(self):
        token = self.pair()
        self.assertEqual(self.call("/v1/unpair", {}, token)[0], 200)
        self.assertEqual(self.call("/v1/devices", token=token)[0], 401)

    def test_five_wrong_codes_invalidate_pairing(self):
        code = self.state.issue_pair_code()
        for _ in range(5):
            self.assertEqual(self.call("/v1/pair", {"code": "00000000" if code != "00000000" else "11111111"})[0], 403)
        self.assertEqual(self.call("/v1/pair", {"code": code})[0], 403)

    def test_confirmations_are_single_use_and_bound_to_pairing(self):
        first = self.pair()
        second = self.pair()
        status, prepared = self.call("/v1/operations/prepare", {"deviceId": "node1", "action": "shutdown", "params": {}}, first)
        self.assertEqual(status, 200)
        self.assertEqual(self.call("/v1/operations/execute", {"confirmationId": prepared["confirmationId"], "requestId": "request-a"}, second)[0], 409)
        status, result = self.call("/v1/operations/execute", {"confirmationId": prepared["confirmationId"], "requestId": "request-a"}, first)
        self.assertEqual(status, 200)
        self.assertEqual(result["state"], "acknowledged")
        self.assertEqual(len(self.adapter.calls), 1)
        self.assertEqual(self.call("/v1/operations/execute", {"confirmationId": prepared["confirmationId"], "requestId": "request-b"}, first)[0], 409)
        self.assertEqual(self.call("/v1/operations/request-a", token=second)[0], 404)

    def test_duplicate_request_id_does_not_repeat_power_action(self):
        token = self.pair()
        _, prepared = self.call("/v1/operations/prepare", {"deviceId": "node1", "action": "shutdown", "params": {}}, token)
        request = {"confirmationId": prepared["confirmationId"], "requestId": "request-c"}
        first = self.call("/v1/operations/execute", request, token)
        second = self.call("/v1/operations/execute", request, token)
        self.assertEqual(first, second)
        self.assertEqual(len(self.adapter.calls), 1)

    def test_lost_write_response_stays_unconfirmed_and_is_not_replayed(self):
        token = self.pair()
        self.adapter.raise_after_write = True
        _, prepared = self.call("/v1/operations/prepare", {"deviceId": "node1", "action": "shutdown", "params": {}}, token)
        request = {"confirmationId": prepared["confirmationId"], "requestId": "request-d"}
        status, result = self.call("/v1/operations/execute", request, token)
        self.assertEqual(status, 200)
        self.assertEqual(result["state"], "unconfirmed")
        self.assertEqual(self.call("/v1/operations/request-d", token=token)[1], result)
        self.assertEqual(self.call("/v1/operations/execute", request, token)[1], result)
        self.assertEqual(len(self.adapter.calls), 1)

    def test_unknown_device_is_rejected_before_confirmation(self):
        token = self.pair()
        status, _ = self.call("/v1/operations/prepare", {"deviceId": "other", "action": "shutdown", "params": {}}, token)
        self.assertEqual(status, 404)
        self.assertFalse(self.adapter.calls)


if __name__ == "__main__":
    unittest.main()
