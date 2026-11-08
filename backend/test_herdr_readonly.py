"""Isolated stdlib tests; never contact an installed core or start agents."""
import importlib.util
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from unittest.mock import patch
import unittest

MODULE = Path(__file__).with_name("herdr_readonly.py")


def load_module():
    spec = importlib.util.spec_from_file_location("spike_projection", MODULE)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def notification(seq, kind: object = "status", address: object = "t7", data=None):
    return {"jsonrpc": "2.0", "method": "event",
            "params": {"seq": seq, "type": kind, "terminal": address,
                       "data": data if data is not None else {"status": {"state": "working"}}}}


def terminal(address="t7", state="live", status=None):
    return {"address": address, "state": state, "status": status}


class ProjectionTests(unittest.TestCase):
    def test_disabled_projection_does_no_observation_or_entropy_io(self):
        mod = load_module()
        def forbidden(*args, **kwargs):
            self.fail("disabled path performed I/O or observed the clock")
        with patch.object(mod.secrets, "token_bytes", forbidden):
            p = mod.Projection(enabled=False, clock=forbidden)
            self.assertFalse(p.snapshot(0, [terminal()]))
            self.assertFalse(p.consume(notification(1)))
            p.offline()
            self.assertEqual(p.view()["connection"], "disabled")
            self.assertEqual(p.view()["sessions"], [])

    def test_retention_caps_and_counts_describe_only_retained_sessions(self):
        p = load_module().Projection()
        records = [terminal("t" + str(i), "finished" if i % 2 else "live") for i in range(100)]
        p.snapshot(0, records)
        view = p.view()
        self.assertEqual(len(view["sessions"]), 64)
        self.assertEqual(view["counts"], {"total": 64, "live": 32, "finished": 32,
                                         "idle": 0, "working": 0, "done": 0,
                                         "blocked": 0, "error": 0, "unknown": 64})
        self.assertTrue(view["truncated"])
        self.assertTrue(view["sessions_truncated"])
        for seq in range(1, 41):
            p.consume(notification(seq, address="t0"))
        view = p.view()
        self.assertEqual(len(view["events"]), 32)
        self.assertEqual([e["seq"] for e in view["events"]], list(range(9, 41)))
        self.assertTrue(view["events_truncated"])
        self.assertEqual(view["counts"]["working"], 1)
        p.consume(notification(41, "created", "t100", terminal("t100")))
        self.assertEqual(len(p.view()["sessions"]), 64)
        p.snapshot(0, [terminal()])
        self.assertFalse(p.view()["truncated"])
        view = p.view()
        view["sessions"][0]["status"] = "SECRET"
        view["counts"]["total"] = 999
        self.assertEqual(p.view()["counts"]["total"], 1)
        self.assertEqual(p.view()["sessions"][0]["status"], "unknown")
        p.snapshot(0, [])
        for seq in range(1, 80):
            p.consume(notification(seq, "created", "t" + str(seq), terminal("t" + str(seq))))
        self.assertEqual(p.view()["counts"]["total"], 64)
        self.assertTrue(p.view()["sessions_truncated"])

    def test_hostile_notifications_are_dropped_without_refresh_or_retention(self):
        p = load_module().Projection(clock=lambda: 10.0)
        p.snapshot(0, [terminal()])
        before = p.view()
        malformed = [None, [], "SECRET", {},
                     {**notification(1), "id": 9},
                     {**notification(1), "jsonrpc": "1.0"},
                     {**notification(1), "method": "SECRET"},
                     {**notification(1), "params": []},
                     notification(True), notification("SECRET"),
                     notification(1, "SECRET"), notification(1, kind=[]),
                     notification(1, data="SECRET"), notification(1, data={}),
                     notification(1, address=[]), notification(1, address="t8\n"),
                     notification(1, "created", data=terminal("t8")),
                     notification(1, "created", data={}),
                     {"jsonrpc": "2.0", "method": "missed", "params": {"seq": 1, "terminals": {}}}]
        for item in malformed:
            with self.subTest(item=item):
                try:
                    accepted = p.consume(item)
                except Exception as exc:
                    self.fail("hostile JSON raised " + type(exc).__name__)
                self.assertFalse(accepted)
                self.assertEqual(p.view(), before)
        self.assertTrue(p.consume(notification(1, "created", "other/t9", terminal("other/t9"))))
        self.assertTrue(p.consume({"jsonrpc": "2.0", "method": "event",
                                   "params": {"seq": 2, "type": "doc", "data": {"name": "SECRET"}}}))
        self.assertEqual(p.view()["sessions"], before["sessions"])
        self.assertEqual(p.view()["events"], [])
        self.assertNotIn("SECRET", repr(p.__dict__))

    def test_freshness_tracks_valid_observations_not_source_time(self):
        now = [100.0]
        p = load_module().Projection(clock=lambda: now[0])
        self.assertIn("stale", p.view())
        self.assertTrue(p.view()["stale"])
        self.assertEqual(p.view()["connection"], "unconfigured")
        p.snapshot(10, [terminal()])
        self.assertEqual(p.view()["observed_at"], 100.0)
        self.assertIsNone(p.view()["last_event_age"])
        now[0] = 130.0
        self.assertFalse(p.view()["stale"])
        now[0] = 130.01
        self.assertTrue(p.view()["stale"])
        heartbeat = {"jsonrpc": "2.0", "method": "heartbeat", "params": {"seq": 10}}
        self.assertTrue(p.consume(heartbeat))
        self.assertFalse(p.view()["stale"])
        self.assertEqual(p.view()["sessions"][0]["observed_at"], 100.0)
        p.consume(notification(11))
        now[0] += 2
        self.assertEqual(p.view()["last_event_age"], 2)
        p.offline()
        self.assertEqual(p.view()["connection"], "offline")
        self.assertTrue(p.view()["offline"])
        self.assertFalse(p.view()["stale"])
        self.assertFalse(p.consume(heartbeat))
        now[0] += 31
        self.assertTrue(p.view()["stale"])
        p.snapshot(0, [])
        self.assertEqual(p.view()["connection"], "online")
        self.assertFalse(p.view()["offline"])
        now[0] += 31
        self.assertFalse(p.consume({**heartbeat, "params": {"seq": 1}}))
        self.assertTrue(p.view()["needs_snapshot"])
        self.assertTrue(p.view()["stale"])

    def test_cursor_rejects_duplicates_and_requires_snapshot_after_gaps(self):
        p = load_module().Projection(clock=lambda: 5.0)
        self.assertFalse(p.consume(notification(1)))
        p.snapshot(10, [terminal()])
        self.assertTrue(p.consume(notification(11)))
        before = p.view()
        for seq in (11, 10, 0):
            self.assertFalse(p.consume(notification(seq, data={"status": {"state": "done"}})))
            self.assertEqual(p.view(), before)
        self.assertFalse(p.consume(notification(13)))
        self.assertTrue(p.view()["needs_snapshot"])
        self.assertFalse(p.consume(notification(12)))
        self.assertTrue(p.consume({"jsonrpc": "2.0", "method": "missed",
                                   "params": {"seq": 15, "terminals": [terminal("t8")]}}))
        self.assertEqual(p.view()["seq"], 15)
        self.assertEqual(len(p.view()["sessions"]), 1)
        self.assertEqual(p.view()["events"], [])
        self.assertFalse(p.consume({"jsonrpc": "2.0", "method": "missed",
                                    "params": {"seq": 14, "terminals": []}}))
        p.offline()
        self.assertFalse(p.consume(notification(16)))
        self.assertTrue(p.view()["needs_snapshot"])
        self.assertTrue(p.snapshot(0, [terminal()]))
        self.assertTrue(p.consume(notification(1)))
        self.assertFalse(p.view()["needs_snapshot"])

    def test_notifications_apply_safe_lifecycle_without_inference(self):
        p = load_module().Projection(clock=lambda: 12.0)
        self.assertTrue(callable(getattr(p, "consume", None)), "consume missing")
        p.snapshot(0, [])
        p.consume(notification(1, "created", data=terminal()))
        p.consume(notification(2))
        self.assertEqual(p.view()["sessions"][0]["status"], "working")
        p.consume(notification(3, data={"status": None, "reported": True,
                                       "records": {"SECRET": {"state": "done"}}}))
        p.consume(notification(4, "finished", data={"exit_code": 0, "reason": "SECRET"}))
        self.assertEqual(p.view()["sessions"][0]["status"], "unknown")
        self.assertEqual(p.view()["sessions"][0]["lifecycle"], "finished")
        p.consume(notification(5, "restarted", data=terminal(status={"state": "idle"})))
        p.consume(notification(6, "lost", data={"reason": "SECRET"}))
        self.assertEqual(p.view()["sessions"][0]["lifecycle"], "live")
        self.assertEqual(p.view()["sessions"][0]["status"], "idle")
        for seq, kind in enumerate(("title", "labels", "foreground", "size", "turn", "keep"), 7):
            self.assertTrue(p.consume(notification(seq, kind, data={"title": "SECRET"})))
        p.consume(notification(13, "removed", data={}))
        self.assertEqual(p.view()["sessions"], [])
        self.assertEqual(p.view()["seq"], 13)
        self.assertEqual([e["type"] for e in p.view()["events"]],
                         ["created", "status", "status", "finished", "restarted", "lost", "removed"])
        self.assertNotIn("SECRET", repr(p.__dict__))
        self.assertNotIn("t7", json.dumps(p.view()))

    def test_snapshot_validates_local_addresses_and_explicit_status(self):
        projection = load_module().Projection()
        statuses = [None, {}, {"state": "SECRET"}, {"state": []}, "SECRET",
                    *({"state": s} for s in ("idle", "working", "done", "blocked", "error"))]
        terminals = [{"address": "t" + str(i), "state": "finished", "status": status,
                      "exit_code": 0, "records": {"root": {"state": "done"}}}
                     for i, status in enumerate(statuses)]
        terminals += [{"address": a, "state": "live", "status": {"state": "idle"}}
                      for a in ("remote/t8", "t8\n", "T8", "t", "../t8", "t8/secret", [], None)]
        terminals += [None, "SECRET", {}, {"address": "t99", "state": "SECRET"}]
        self.assertTrue(projection.snapshot(0, terminals))
        sessions = projection.view()["sessions"]
        self.assertEqual(len(sessions), len(statuses))
        self.assertEqual([s["status"] for s in sessions],
                         ["unknown"] * 5 + ["idle", "working", "done", "blocked", "error"])
        self.assertEqual({s["lifecycle"] for s in sessions}, {"finished"})
        self.assertNotIn("SECRET", repr(projection.__dict__))
        for seq, records in [(True, []), (-1, []), (2**64, []), ("SECRET", []),
                             (1, {}), (1, None)]:
            self.assertFalse(projection.snapshot(seq, records))
        self.assertEqual(projection.view()["sessions"], sessions)

    def test_snapshot_retains_only_safe_metadata(self):
        self.assertTrue(MODULE.exists(), "projection implementation missing")
        mod = load_module()
        projection = mod.Projection(clock=lambda: 100.0)
        secret = "SECRET:/private/path@host:token"
        terminal = {"address": "t7", "state": "live", "name": secret,
                    "title": secret, "argv": [secret], "cwd": secret,
                    "labels": {"project": secret}, "records": {secret: secret},
                    "status": {"state": "working", "msg": secret, "app": secret},
                    "created_ms": secret, "hostname": secret}
        self.assertTrue(projection.snapshot(7, [terminal]))
        view = projection.view()
        session = view["sessions"][0]
        self.assertEqual(set(session), {"id", "display_name", "project", "host",
                                        "lifecycle", "status", "observed_at"})
        self.assertRegex(session["id"], r"^[a-f0-9]{64}$")
        self.assertEqual(session["display_name"], "Session")
        self.assertEqual(session["project"], "Unknown project")
        self.assertEqual(session["host"], "Local host")
        self.assertEqual(session["lifecycle"], "live")
        self.assertEqual(session["status"], "working")
        self.assertEqual(session["observed_at"], 100.0)
        self.assertNotIn(secret, json.dumps(view))
        self.assertNotIn("t7", json.dumps(view))
        self.assertNotIn(secret, repr(projection.__dict__))
        other = mod.Projection()
        other.snapshot(7, [terminal])
        self.assertNotEqual(session["id"], other.view()["sessions"][0]["id"])
        projection.snapshot(8, [terminal])
        self.assertEqual(session["id"], projection.view()["sessions"][0]["id"])


class UnixStub:
    """One bounded local AF_UNIX conversation; synthetic records only."""

    def __init__(self, handler):
        self.handler = handler
        self.requests = []
        self.errors = []
        self.stopping = threading.Event()

    def __enter__(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="rpc-", dir=os.environ["TMPDIR"])
        os.chmod(self.tmp.name, 0o700)
        self.path = str(Path(self.tmp.name) / "core.sock")
        self.server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.server.bind(self.path)
        self.server.listen(1)
        self.server.settimeout(0.05)
        self.thread = threading.Thread(target=self.run)
        self.thread.start()
        return self

    def run(self):
        try:
            while not self.stopping.is_set():
                try:
                    conn, _ = self.server.accept()
                    break
                except TimeoutError:
                    continue
            else:
                return
            with conn, conn.makefile("rb") as stream:
                conn.settimeout(2)
                for _ in range(4):
                    raw = stream.readline(262145)
                    if not raw:
                        break
                    request = json.loads(raw)
                    self.requests.append(request)
                    result = self.handler(request)
                    if isinstance(result, bytes):
                        conn.sendall(result)
                    else:
                        conn.sendall(json.dumps({"jsonrpc": "2.0", "id": request["id"],
                                                 "result": result}).encode() + b"\n")
        except (TimeoutError, BrokenPipeError, ConnectionResetError):
            pass
        except Exception as exc:
            self.errors.append(type(exc).__name__)

    def __exit__(self, *args):
        self.stopping.set()
        self.thread.join(3)
        self.server.close()
        self.tmp.cleanup()
        if self.thread.is_alive() or self.errors:
            raise AssertionError("stub did not finish cleanly: " + repr(self.errors))


def hello():
    return {"generation": 1, "version": "0.1.18", "framed": False,
            "core": {"id": "SECRET", "name": "SECRET"}, "methods": [], "features": []}


class CliTests(unittest.TestCase):
    def test_cli_errors_are_generic_without_paths_or_raw_rpc(self):
        cases = [(["--enabled"], "unconfigured"),
                 (["--enabled", "--socket"], "unconfigured"),
                 (["--enabled", "--socket", "/SECRET", "--method", "terminal.send"], "unconfigured"),
                 (["--enabled", "--socket", "/SECRET", "--socket", "/SECOND"], "unconfigured"),
                 (["--enabled", "--socket", "relative-SECRET"], "unconfigured"),
                 (["--enabled", "--socket", str(Path(os.environ["TMPDIR"]) / "missing-SECRET" / "s")], "offline")]
        for args, expected in cases:
            with self.subTest(expected=expected):
                result = subprocess.run([sys.executable, str(MODULE), *args], capture_output=True,
                                        text=True, timeout=8)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stderr, "")
                self.assertEqual(json.loads(result.stdout), {"connection": expected})
        for result_data, expected in [({**hello(), "version": "SECRET"}, "incompatible"),
                                     ({"terminals": "SECRET"}, "offline")]:
            def answer(request):
                if expected == "offline" and request["method"] == "hello":
                    return hello()
                return result_data
            with UnixStub(answer) as stub:
                result = subprocess.run([sys.executable, str(MODULE), "--enabled", "--socket", stub.path],
                                        capture_output=True, text=True, timeout=8)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stderr, "")
                self.assertEqual(json.loads(result.stdout), {"connection": expected})
        result = subprocess.run([sys.executable, str(MODULE)], capture_output=True, timeout=8)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b"", b""))

    def test_enabled_cli_prints_one_safe_inventory(self):
        def answer(request):
            if request["method"] == "hello":
                return hello()
            return {"terminals": [{**terminal(), "cwd": "SECRET", "name": "SECRET"}],
                    "machines": [{"name": "SECRET"}], "hidden_finished": 0}
        with UnixStub(answer) as stub:
            result = subprocess.run([sys.executable, str(MODULE), "--socket", stub.path, "--enabled"],
                                    capture_output=True, text=True, timeout=8)
            self.assertEqual(result.returncode, 0)
            self.assertTrue(result.stdout.strip(), "enabled CLI produced no inventory")
            view = json.loads(result.stdout)
            self.assertEqual(view["counts"]["total"], 1)
            self.assertEqual(view["sessions"][0]["status"], "unknown")
            self.assertEqual(view["connection"], "online")
            self.assertNotIn("SECRET", result.stdout + result.stderr)
            self.assertNotIn(stub.path, result.stdout + result.stderr)
            self.assertEqual(result.stderr, "")
            self.assertEqual([r["method"] for r in stub.requests], ["hello", "terminal.list"])

    def test_disabled_entrypoint_performs_no_application_io(self):
        mod = load_module()
        self.assertTrue(callable(getattr(mod, "main", None)), "CLI entrypoint missing")
        with patch.object(mod, "ReadOnlyClient", side_effect=AssertionError("unexpected client")), \
                patch.object(mod, "Projection", side_effect=AssertionError("unexpected projection")), \
                patch("builtins.print", side_effect=AssertionError("unexpected output")), \
                patch.object(mod.os, "open", side_effect=AssertionError("unexpected file read")):
            self.assertEqual(mod.main([]), 0)
            self.assertEqual(mod.main(["--socket", "/SECRET"]), 0)


class ClientTests(unittest.TestCase):
    def test_generation_error_is_classified_without_raw_message(self):
        mod = load_module()
        def answer(request):
            return json.dumps({"jsonrpc": "2.0", "id": request["id"],
                               "error": {"code": -32000, "message": "SECRET",
                                         "data": {"kind": "unsupported_generation"}}}).encode() + b"\n"
        with UnixStub(answer) as stub:
            with mod.ReadOnlyClient(stub.path) as client:
                with self.assertRaisesRegex(Exception, "^incompatible$"):
                    client.request("hello")
                self.assertNotIn("SECRET", repr(client.__dict__))

    def test_subscription_rejects_non_notifications_without_raw_errors(self):
        mod = load_module()
        for value in ("SECRET", {}, {"jsonrpc": "2.0", "id": 1, "result": "SECRET"},
                      {"jsonrpc": "2.0", "method": "SECRET", "params": {}},
                      {"jsonrpc": "2.0", "method": "event", "params": None}):
            def answer(request):
                if request["method"] == "hello":
                    return hello()
                reply = {"jsonrpc": "2.0", "id": request["id"], "result": {"seq": 0, "terminals": []}}
                return (json.dumps(reply) + "\n" + json.dumps(value) + "\n").encode()
            with UnixStub(answer) as stub:
                with mod.ReadOnlyClient(stub.path) as client:
                    client.request("hello")
                    client.request("events.subscribe")
                    with self.assertRaisesRegex(Exception, "^offline$"):
                        client.read_notification()
                    self.assertNotIn("SECRET", repr(client.__dict__))

    def test_invalid_inventory_or_subscription_shapes_are_rejected(self):
        mod = load_module()
        cases = [("terminal.list", {}), ("terminal.list", {"terminals": "SECRET"}),
                 ("events.subscribe", {"terminals": [], "seq": True}),
                 ("events.subscribe", {"terminals": [], "seq": -1}),
                 ("events.subscribe", {"terminals": [], "seq": 1, "channel": 2})]
        for method, payload in cases:
            with self.subTest(method=method), UnixStub(lambda r: hello() if r["method"] == "hello" else payload) as stub:
                with mod.ReadOnlyClient(stub.path) as client:
                    client.request("hello")
                    with self.assertRaisesRegex(Exception, "^offline$"):
                        client.request(method)

    def test_plain_subscription_dedicates_connection_to_notifications(self):
        mod = load_module()
        def answer(request):
            if request["method"] == "hello":
                return hello()
            snapshot = {"jsonrpc": "2.0", "id": request["id"],
                        "result": {"seq": 7, "terminals": [terminal()]}}
            return (json.dumps(snapshot) + "\n" + json.dumps(notification(8)) + "\n").encode()
        with UnixStub(answer) as stub:
            with mod.ReadOnlyClient(stub.path) as client:
                client.request("hello", {"generation": 1, "framed": False})
                snapshot = client.request("events.subscribe", {"labels": {}})
                p = mod.Projection()
                p.snapshot(snapshot["seq"], snapshot["terminals"])
                self.assertTrue(callable(getattr(client, "read_notification", None)))
                p.consume(client.read_notification())
                self.assertEqual(p.view()["sessions"][0]["status"], "working")
                for method in ("hello", "terminal.list", "events.subscribe"):
                    with self.assertRaisesRegex(Exception, "^unconfigured$"):
                        client.request(method)
            self.assertEqual([r["method"] for r in stub.requests], ["hello", "events.subscribe"])
            self.assertEqual(stub.requests[1]["params"], {"labels": {}})

    def test_incompatible_hello_never_allows_inventory(self):
        mod = load_module()
        for changed in ({"generation": 2}, {"generation": True}, {"version": "0.1.19"},
                        {"version": "0.1.17"}, {"version": "SECRET"}, {"framed": True}):
            with self.subTest(changed=changed), UnixStub(lambda r: {**hello(), **changed}) as stub:
                with mod.ReadOnlyClient(stub.path) as client:
                    with self.assertRaisesRegex(Exception, "^incompatible$"):
                        client.request("hello")
                    with self.assertRaisesRegex(Exception, "^unconfigured$"):
                        client.request("terminal.list")
                self.assertEqual([r["method"] for r in stub.requests], ["hello"])
        with UnixStub(lambda r: hello()) as stub:
            with mod.ReadOnlyClient(stub.path) as client:
                with self.assertRaisesRegex(Exception, "^unconfigured$"):
                    client.request("terminal.list")
                with self.assertRaisesRegex(Exception, "^unconfigured$"):
                    client.request("events.subscribe")
            self.assertEqual(stub.requests, [])

    def test_rpc_frames_are_bounded_and_malformed_payloads_are_generic(self):
        mod = load_module()
        oversized = json.dumps({"jsonrpc": "2.0", "id": 1, "result": {"SECRET": "x" * 262144}}).encode() + b"\n"
        cases = [oversized, b"SECRET\n", b"\xff\n", b"[]\n",
                 b'{"jsonrpc":"2.0","id":2,"result":{}}\n',
                 b'{"jsonrpc":"2.0","id":true,"result":{}}\n',
                 b'{"jsonrpc":"2.0","id":1,"result":{},"error":{"message":"SECRET"}}\n',
                 b'{"jsonrpc":"2.0","id":1,"result":{"SECRET":NaN}}\n',
                 b'{"jsonrpc":"2.0","id":1,"id":1,"result":{}}\n',
                 b'{"jsonrpc":"2.0","id":1,"result":null}\n',
                 b"[" * 1200 + b"]" * 1200 + b"\n"]
        for raw in cases:
            with self.subTest(size=len(raw)), UnixStub(lambda r: raw) as stub:
                with mod.ReadOnlyClient(stub.path) as client:
                    with self.assertRaisesRegex(Exception, "^offline$"):
                        client.request("hello")

    def test_exact_frame_limit_includes_newline(self):
        mod = load_module()
        base = json.dumps({"jsonrpc": "2.0", "id": 1, "result": hello()}).encode()
        for extra in (0, 1):
            raw = base + b" " * (mod.MAX_FRAME - len(base) - 1 + extra) + b"\n"
            with self.subTest(extra=extra), UnixStub(lambda r: raw) as stub:
                with mod.ReadOnlyClient(stub.path) as client:
                    if extra:
                        with self.assertRaisesRegex(Exception, "^offline$"):
                            client.request("hello")
                    else:
                        self.assertEqual(client.request("hello")["version"], "0.1.18")

    def test_eof_mid_frame_is_generic_offline(self):
        mod = load_module()
        reader, writer = socket.socketpair()
        with writer, mod.ReadOnlyClient("/unused-test-socket") as client:
            client._socket = reader
            writer.sendall(b'{"SECRET":')
            writer.shutdown(socket.SHUT_WR)
            with self.assertRaisesRegex(Exception, "^offline$"):
                client.request("hello")

    def test_slow_drip_does_not_extend_total_frame_deadline(self):
        import time
        mod = load_module()
        reader, writer = socket.socketpair()
        stop = threading.Event()
        def drip():
            try:
                for _ in range(200):
                    writer.sendall(b" ")
                    if stop.wait(0.05):
                        break
            except OSError:
                pass  # expected when client closes on its deadline
        thread = threading.Thread(target=drip, daemon=True)
        with writer, mod.ReadOnlyClient("/unused-test-socket") as client:
            client._socket = reader
            thread.start()
            started = time.monotonic()
            try:
                with self.assertRaisesRegex(Exception, "^offline$"):
                    client.request("hello")
                elapsed = time.monotonic() - started
                self.assertGreaterEqual(elapsed, 4.5)
                self.assertLess(elapsed, 7)
            finally:
                stop.set()
                thread.join(timeout=2)
            self.assertFalse(thread.is_alive())

    def test_peer_credentials_are_checked_before_any_rpc_bytes(self):
        mod = load_module()
        import struct
        for uid in (0, os.getuid() + 1):
            with self.subTest(uid=uid), UnixStub(lambda r: hello()) as stub:
                with patch.object(socket.socket, "getsockopt", return_value=struct.pack("3i", 1, uid, 1)):
                    with mod.ReadOnlyClient(stub.path) as client:
                        with self.assertRaisesRegex(Exception, "^unconfigured$"):
                            client.request("hello")
                self.assertEqual(stub.requests, [])

    def test_socket_directory_must_be_private_same_nonroot_owner(self):
        mod = load_module()
        for mode in (0o755, 0o770, 0o1777):
            with self.subTest(mode=mode), UnixStub(lambda r: hello()) as stub:
                os.chmod(stub.tmp.name, mode)
                with mod.ReadOnlyClient(stub.path) as client:
                    with self.assertRaisesRegex(Exception, "^unconfigured$"):
                        client.request("hello")
                self.assertEqual(stub.requests, [])
        with UnixStub(lambda r: hello()) as stub:
            with patch.object(mod.os, "geteuid", return_value=0):
                with mod.ReadOnlyClient(stub.path) as client:
                    with self.assertRaisesRegex(Exception, "^unconfigured$"):
                        client.request("hello")
            self.assertEqual(stub.requests, [])
        with tempfile.TemporaryDirectory(dir=os.environ["TMPDIR"]) as directory:
            regular = Path(directory) / "not-socket"
            regular.write_text("SECRET")
            with mod.ReadOnlyClient(str(regular)) as client:
                with self.assertRaisesRegex(Exception, "^unconfigured$"):
                    client.request("hello")
            link = Path(directory) / "link"
            link.symlink_to(regular)
            with mod.ReadOnlyClient(str(link)) as client:
                with self.assertRaisesRegex(Exception, "^unconfigured$"):
                    client.request("hello")

    def test_request_rejects_every_non_fixed_method_or_parameter_before_io(self):
        mod = load_module()
        cases = [(name, None) for name in ("exec", "terminal.read", "terminal.get", "terminal.send",
                                           "terminal.attach", "rpc.discover", "SECRET", [], None)]
        cases += [("hello", p) for p in ({}, {"generation": 1, "framed": True},
                                        {"generation": True, "framed": False},
                                        {"generation": 1, "framed": 0}, {"core": "SECRET"})]
        cases += [("terminal.list", p) for p in ({}, {"all": False, "labels": {}},
                                                {"all": True, "labels": {"SECRET": "SECRET"}})]
        cases += [("events.subscribe", p) for p in ({"terminal": "t7"}, {"labels": {}, "on": "SECRET"})]
        with patch.object(mod.socket, "socket", side_effect=AssertionError("unexpected I/O")):
            for method, params in cases:
                with self.subTest(method=method, params=params):
                    try:
                        mod.ReadOnlyClient("/SECRET").request(method, params)
                    except Exception as exc:
                        self.assertEqual(str(exc), "unconfigured")
                    else:
                        self.fail("unsafe RPC accepted")

    def test_local_plain_rpc_handshake_and_inventory(self):
        mod = load_module()
        self.assertTrue(hasattr(mod, "ReadOnlyClient"), "read-only client missing")
        def answer(request):
            return hello() if request["method"] == "hello" else {"terminals": [terminal()]}
        with UnixStub(answer) as stub:
            with mod.ReadOnlyClient(stub.path) as client:
                self.assertEqual(client.request("hello")["version"], "0.1.18")
                self.assertEqual(client.request("terminal.list")["terminals"], [terminal()])
            self.assertEqual([r["method"] for r in stub.requests], ["hello", "terminal.list"])
            self.assertEqual([r["params"] for r in stub.requests],
                             [{"generation": 1, "framed": False}, {"all": True, "labels": {}}])
            self.assertEqual([r["id"] for r in stub.requests], [1, 2])


if __name__ == "__main__":
    unittest.main()
