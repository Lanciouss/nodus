"""Offline-only checks; scratch sockets never use /tmp.

TDD execution record (Python 3.13.5): policy absent -> FAIL -> PASS;
UNIX server absent -> 3 FAIL -> PASS; opaque relay returned 403 -> FAIL -> PASS;
bridge absent -> FAIL -> PASS; queued-payload regressions -> 2 FAIL -> PASS.
Run: python3 -B -W error::ResourceWarning -m unittest -v test_egress
Bridge coverage uses util-linux unshare in a private user/network namespace.
"""
import importlib.util
import os
import pathlib
import socket
import stat
import tempfile
import threading
import time
import unittest
from unittest.mock import patch


class PolicyTests(unittest.TestCase):
    def test_exact_connect_allowlist_and_no_request_payload(self):
        spec = importlib.util.find_spec("egress")
        self.assertIsNotNone(spec, "egress CONNECT policy is not implemented")
        import egress
        for host in ("agentrouter.org", "chatgpt.com", "api.openai.com"):
            with self.subTest(host=host):
                self.assertEqual(egress._target(
                    f"CONNECT {host}:443 HTTP/1.1\r\nHost: {host}:443\r\n\r\n".encode()), host)
        invalid = [
            b"CONNECT auth.openai.com:443 HTTP/1.1\r\n\r\n",
            b"CONNECT localhost:443 HTTP/1.1\r\n\r\n",
            b"CONNECT 127.0.0.1:443 HTTP/1.1\r\n\r\n",
            b"CONNECT [::1]:443 HTTP/1.1\r\n\r\n",
            b"CONNECT agentrouter.org:80 HTTP/1.1\r\n\r\n",
            b"CONNECT agentrouter.org.:443 HTTP/1.1\r\n\r\n",
            b"CONNECT AGENTROUTER.ORG:443 HTTP/1.1\r\n\r\n",
            b"CONNECT agentrouter.org@127.0.0.1:443 HTTP/1.1\r\n\r\n",
            b"CONNECT agentrouter.org:443 HTTP/1.0\r\n\r\n",
            b"GET https://agentrouter.org/ HTTP/1.1\r\n\r\n",
            b"CONNECT agentrouter.org:443 HTTP/1.1\n\n",
            b"CONNECT agentrouter.org:443 HTTP/1.1\r\n Content-Length: 3\r\n\r\n",
            b"CONNECT agentrouter.org:443 HTTP/1.1\r\nTransfer-Encoding: chunked\r\n\r\n",
            b"CONNECT agentrouter.org:443 HTTP/1.1\r\nContent-Length: 0\r\n\r\n",
            b"CONNECT agentrouter.org:443 HTTP/1.1\r\nBad\r\n\r\n",
            b"CONNECT agentrouter.org:443 HTTP/1.1\r\nHost: bad.example\r\n\r\n",
            b"CONNECT agentrouter.org:443 HTTP/1.1\r\n\r\npayload",
            b"CONNECT agentrouter.org:443 HTTP/1.1\r\nX: " + b"a" * 8192 + b"\r\n\r\n",
        ]
        for raw in invalid:
            with self.subTest(raw=raw[:80]):
                with self.assertRaises(ValueError):
                    egress._target(raw)

    def test_public_dns_answers_only(self):
        import egress
        self.assertTrue(callable(getattr(egress, "_public", None)), "IP filter is missing")
        for ip in ("8.8.8.8", "1.1.1.1", "2606:4700:4700::1111"):
            self.assertTrue(egress._public(ip), ip)
        for ip in ("127.0.0.1", "10.0.0.1", "169.254.169.254", "192.168.1.1",
                   "100.64.0.1", "0.0.0.0", "255.255.255.255", "192.0.2.1",
                   "224.0.0.1", "240.0.0.1", "::", "::1", "fc00::1", "fe80::1",
                   "ff02::1", "2001:db8::1", "::ffff:8.8.8.8", "2002:7f00:1::",
                   "2606:4700:4700::1111%lo", "not-an-ip"):
            self.assertFalse(egress._public(ip), ip)


class DialTests(unittest.TestCase):
    def test_resolver_timeout_kills_and_reaps_child(self):
        import egress
        import subprocess
        real_run = subprocess.run
        children = []
        real_popen = subprocess.Popen
        def capture(*args, **kwargs):
            child = real_popen(*args, **kwargs)
            children.append(child)
            return child
        def sleeping_resolver(args, **kwargs):
            args = list(args)
            args[4] = "import time; time.sleep(60)"
            return real_run(args, **kwargs)
        start = time.monotonic()
        with patch("egress.subprocess.run", side_effect=sleeping_resolver):
            with patch("subprocess.Popen", side_effect=capture):
                with self.assertRaises(subprocess.TimeoutExpired):
                    egress._resolve("api.openai.com", start + 0.15)
        self.assertLess(time.monotonic() - start, 1)
        self.assertEqual(len(children), 1)
        self.assertIsNotNone(children[0].returncode)
        with self.assertRaises(ChildProcessError):
            os.waitpid(children[0].pid, os.WNOHANG)

    def test_resolver_fails_closed_and_dials_numeric_ip(self):
        import egress
        self.assertTrue(callable(getattr(egress, "_connect", None)), "numeric dial missing")
        from types import SimpleNamespace
        from unittest.mock import MagicMock
        import subprocess
        deadline = time.monotonic() + 10
        with patch("egress.subprocess.run", return_value=SimpleNamespace(stdout='["8.8.8.8"]')) as resolve:
            fake = MagicMock()
            with patch("egress.socket.socket", return_value=fake) as factory:
                self.assertIs(egress._connect("api.openai.com", deadline, threading.Event()), fake)
                factory.assert_called_once_with(socket.AF_INET, socket.SOCK_STREAM)
                fake.connect.assert_called_once_with(("8.8.8.8", 443))
            self.assertLessEqual(resolve.call_args.kwargs["timeout"], 2)
            self.assertEqual(resolve.call_args.kwargs["stderr"], subprocess.DEVNULL)
            self.assertEqual(resolve.call_args.kwargs["env"], {})
        for result in ('["8.8.8.8", "127.0.0.1"]', '[]', '["fc00::1"]'):
            with patch("egress.subprocess.run", return_value=SimpleNamespace(stdout=result)):
                with patch("egress.socket.socket") as factory:
                    with self.assertRaises(ValueError):
                        egress._connect("api.openai.com", deadline, threading.Event())
                    factory.assert_not_called()
        # Numeric-only getaddrinfo exercises the real isolated resolver subprocess;
        # AI_NUMERICHOST behavior in libc means this literal needs no DNS query.
        self.assertEqual(egress._resolve("8.8.8.8", deadline), ["8.8.8.8"])


class UnixTests(unittest.TestCase):
    def setUp(self):
        import egress
        self.egress = egress
        self.assertTrue(callable(getattr(egress, "unix_proxy", None)), "UNIX proxy missing")
        self.temp = tempfile.TemporaryDirectory(prefix="egress-", dir=os.environ["TMPDIR"])
        self.addCleanup(self.temp.cleanup)
        self.path = str(pathlib.Path(self.temp.name) / "proxy.sock")

    def client(self):
        client = socket.socket(socket.AF_UNIX)
        self.addCleanup(client.close)
        client.settimeout(2)
        client.connect(self.path)
        return client

    def test_unix_denies_auth_refresh_without_dns_or_host_listener(self):
        with patch("socket.getaddrinfo", side_effect=AssertionError("DNS forbidden")):
            with self.egress.unix_proxy(self.path) as server:
                self.assertEqual(stat.S_IMODE(os.stat(self.temp.name).st_mode), 0o700)
                self.assertEqual(stat.S_IMODE(os.stat(self.path).st_mode), 0o600)
                self.assertEqual(server.listener.family, socket.AF_UNIX)
                self.client().sendall(b"CONNECT auth.openai.com:443 HTTP/1.1\r\n\r\n")
                client = self.client()
                client.sendall(b"CONNECT auth.openai.com:443 HTTP/1.1\r\n\r\n")
                self.assertTrue(client.recv(1024).startswith(b"HTTP/1.1 403"))
                self.assertEqual(server.counts, {})
                self.assertGreaterEqual(server.connection_attempts, 1)
        self.assertFalse(os.path.exists(self.path))
        self.assertFalse(server.thread.is_alive())
        self.assertEqual(server.workers, {})

    def test_allowed_connect_relays_opaque_bytes_and_counts_success_only(self):
        local, remote = socket.socketpair()
        self.addCleanup(local.close)
        self.addCleanup(remote.close)
        remote.settimeout(2)
        with patch("egress._connect", return_value=local) as connect:
            with self.egress.unix_proxy(self.path) as server:
                client = self.client()
                client.sendall(b"CONNECT api.openai.com:443 HTTP/1.1\r\n\r\n")
                self.assertEqual(client.recv(1024), b"HTTP/1.1 200 Connection Established\r\n\r\n")
                payload = b"\x16\x03\x01\x00\x07opaque\x00"
                client.sendall(payload)
                self.assertEqual(remote.recv(1024), payload)
                remote.sendall(payload[::-1])
                self.assertEqual(client.recv(1024), payload[::-1])
                self.assertEqual(server.counts, {"api.openai.com": 1})
                self.assertEqual(connect.call_args.args[0], "api.openai.com")
                client.shutdown(socket.SHUT_WR)
                self.assertEqual(remote.recv(1), b"")
                remote.sendall(b"last response")
                self.assertEqual(client.recv(1024), b"last response")
                remote.shutdown(socket.SHUT_WR)
                self.assertEqual(client.recv(1), b"")
        self.assertEqual(server.workers, {})

    def test_failed_dial_denied_without_success_count(self):
        with patch("egress._connect", side_effect=OSError("synthetic failure")):
            with self.egress.unix_proxy(self.path) as server:
                client = self.client()
                client.sendall(b"CONNECT api.openai.com:443 HTTP/1.1\r\n\r\n")
                self.assertTrue(client.recv(1024).startswith(b"HTTP/1.1 403"))
                self.assertEqual(server.counts, {})

    def test_bridge_in_private_network_namespace_only(self):
        import subprocess
        import sys
        self.assertTrue(callable(getattr(self.egress, "bridge", None)), "TCP bridge missing")
        code = '''
import fcntl, socket, struct, sys, egress
assert egress.UNIX_PATH == "/run/egress.sock"
egress.UNIX_PATH = sys.argv[1]
with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as control:
    flags = fcntl.ioctl(control, 0x8913, struct.pack("16sH22x", b"lo", 0))
    current = struct.unpack("16sH22x", flags)[1]
    fcntl.ioctl(control, 0x8914, struct.pack("16sH22x", b"lo", current | 1))
server = egress.bridge()
try:
    assert server.listener.getsockname() == ("127.0.0.1", server.port)
    assert server.port > 0
    with socket.create_connection(("127.0.0.1", server.port), timeout=2) as client:
        client.sendall(b"CONNECT auth.openai.com:443 HTTP/1.1\\r\\n\\r\\n")
        assert client.recv(1024).startswith(b"HTTP/1.1 403")
finally:
    server.close()
assert not server.thread.is_alive() and not server.workers
print("private-namespace bridge: OK")
'''
        with self.egress.unix_proxy(self.path) as server:
            result = subprocess.run(["/usr/bin/unshare", "--user", "--map-current-user", "--net", "--keep-caps",
                                     sys.executable, "-B", "-c", code, self.path],
                                    capture_output=True, text=True, timeout=10,
                                    env={"PYTHONPATH": str(pathlib.Path(__file__).parent)})
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("private-namespace bridge: OK", result.stdout)
            self.assertEqual(server.counts, {})

    def test_queued_bytes_before_200_are_denied(self):
        local, remote = socket.socketpair()
        self.addCleanup(local.close)
        self.addCleanup(remote.close)
        started, proceed = threading.Event(), threading.Event()
        def dial(*_):
            started.set()
            self.assertTrue(proceed.wait(2))
            return local
        with patch("egress._connect", side_effect=dial):
            with self.egress.unix_proxy(self.path) as server:
                client = self.client()
                client.sendall(b"CONNECT api.openai.com:443 HTTP/1.1\r\n\r\n")
                self.assertTrue(started.wait(2))
                client.sendall(b"unsolicited bytes before the tunnel opens")
                proceed.set()
                self.assertTrue(client.recv(1024).startswith(b"HTTP/1.1 403"))
                self.assertEqual(server.counts, {})

    def test_header_boundary_cannot_hide_queued_payload(self):
        prefix = b"CONNECT api.openai.com:443 HTTP/1.1\r\nX: "
        raw = prefix + b"a" * (8192 - len(prefix) - 4) + b"\r\n\r\n" + b"payload"
        with patch("egress._connect", side_effect=OSError("synthetic dial")) as connect:
            with self.egress.unix_proxy(self.path):
                client = self.client()
                client.sendall(raw)
                self.assertTrue(client.recv(1024).startswith(b"HTTP/1.1 403"))
                connect.assert_not_called()

    def test_connection_limit_and_thread_cleanup(self):
        with self.egress.unix_proxy(self.path) as server:
            for _ in range(self.egress.MAX_CONNECTIONS):
                self.client()
            end = time.monotonic() + 2
            while len(server.workers) < self.egress.MAX_CONNECTIONS and time.monotonic() < end:
                time.sleep(0.01)
            extra = self.client()
            self.assertEqual(extra.recv(1), b"")
            self.assertEqual(len(server.workers), self.egress.MAX_CONNECTIONS)
        self.assertEqual(server.workers, {})
        self.assertFalse(any(t.name.startswith("egress-") for t in threading.enumerate()))
        server.close()  # Idempotent shutdown.

    def test_foreign_uid_rejected(self):
        with patch("egress.struct.unpack", return_value=(123, os.getuid() + 1, 123)):
            with self.egress.unix_proxy(self.path) as server:
                client = self.client()
                self.assertEqual(client.recv(1), b"")
                self.assertEqual(server.counts, {})

    def test_relay_backpressure_obeys_absolute_lifetime(self):
        local, remote = socket.socketpair()
        self.addCleanup(local.close)
        self.addCleanup(remote.close)
        local.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 4096)
        with patch("egress._connect", return_value=local), patch.object(self.egress, "LIFETIME", 0.2):
            with self.egress.unix_proxy(self.path) as server:
                client = self.client()
                client.sendall(b"CONNECT api.openai.com:443 HTTP/1.1\r\n\r\n")
                self.assertTrue(client.recv(1024).startswith(b"HTTP/1.1 200"))
                start = time.monotonic()
                try:
                    client.sendall(b"x" * 1024 * 1024)  # Remote never drains the tunnel.
                except (BrokenPipeError, ConnectionResetError):
                    pass
                try:
                    self.assertEqual(client.recv(1), b"")
                except ConnectionResetError:
                    pass
                self.assertLess(time.monotonic() - start, 1)
        self.assertEqual(server.workers, {})

    def test_reject_root_and_unsafe_parent(self):
        with patch("os.geteuid", return_value=0):
            with self.assertRaises(PermissionError):
                with self.egress.unix_proxy(self.path):
                    self.fail("root accepted")
        os.chmod(self.temp.name, 0o755)
        with self.assertRaises(PermissionError):
            with self.egress.unix_proxy(self.path):
                self.fail("unsafe directory accepted")

    def test_request_absolute_deadline_and_close_join(self):
        with patch.object(self.egress, "LIFETIME", 0.2):
            with self.egress.unix_proxy(self.path) as server:
                client = self.client()
                start = time.monotonic()
                for _ in range(10):
                    try:
                        client.sendall(b"C")
                    except BrokenPipeError:
                        break
                    time.sleep(0.04)
                try:
                    reply = client.recv(1024)
                except ConnectionResetError:  # Closing with unread drip bytes may reset.
                    reply = b""
                self.assertIn(reply, (b"", b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n"))
                self.assertLess(time.monotonic() - start, 1)
                self.client()  # idle accepted client must not outlive close
        self.assertFalse(server.thread.is_alive())
        self.assertEqual(server.workers, {})


if __name__ == "__main__":
    unittest.main()
