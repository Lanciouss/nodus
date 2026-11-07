"""Real hc integration tests. Run ONLY inside the documented disposable sandbox.

The mutating calls below are test-harness operations, never adapter capabilities.
No provider credentials, real agents, power controls, or host sessions are used.
"""
import json
import os
from pathlib import Path
import socket
import struct
import subprocess
import sys
import time
import unittest
from typing import Any

SOCKET = "/work/run/core.sock"
EVIDENCE: dict[str, Any] = {"kind": "real-herdr-synthetic-program-tests"}


def hc(*args, timeout=15):
    result = subprocess.run(["/hc", *args], capture_output=True, text=True, timeout=timeout)
    if result.returncode:
        raise AssertionError(f"scratch hc {args[0]} failed: {result.stderr[:500]}")
    return json.loads(result.stdout)


def connect():
    sock = socket.socket(socket.AF_UNIX)
    sock.settimeout(8)
    sock.connect(SOCKET)
    return sock


def receive(stream):
    line = stream.readline(262145)
    if not line or len(line) > 262144:
        raise AssertionError("empty or oversized scratch RPC frame")
    return json.loads(line)


def rpc(sock, stream, method, params=None, call_id=1):
    sock.sendall(json.dumps({"jsonrpc": "2.0", "id": call_id,
                            "method": method, "params": params or {}}).encode() + b"\n")
    reply = receive(stream)
    if "error" in reply:
        raise AssertionError(f"scratch RPC failed: {reply['error']}")
    return reply["result"]


def subscribe():
    sock = connect()
    stream = sock.makefile("rb")
    snapshot = rpc(sock, stream, "events.subscribe", {"labels": {}})
    return sock, stream, snapshot


def until(stream, predicate, seconds=8):
    deadline = time.monotonic() + seconds
    for _ in range(256):
        if time.monotonic() > deadline:
            break
        message = receive(stream)
        if predicate(message):
            return message
    raise AssertionError("expected scratch event did not arrive within bound")


def emit(state):
    print(f"\033]7501;state={state}\033\\", end="", flush=True)


def fixture(mode):
    """Deterministic programs, explicitly NOT Codex/Hermes impersonations."""
    if mode == "states":
        for state in ("idle", "working", "blocked", "error", "done"):
            emit(state)
            time.sleep(0.15)
        time.sleep(30)
    elif mode == "parent":
        emit("idle")
        child = hc("run", "--bg", "--name", "fixture-child", "--no-notify",
                   "python3", __file__, "--fixture", "child", os.environ["HC_TERMINAL_ID"])
        for line in sys.stdin:
            if "NODUS_CHILD_OK" in line:
                waited = hc("wait", "--children", "all", "--timeout", "5")
                Path("/work/receipt.json").write_text(json.dumps({
                    "received": True, "child": child["address"],
                    "parent": os.environ["HC_TERMINAL_ID"], "wait": waited}))
                emit("done")
                time.sleep(30)
                break
    elif mode == "child":
        emit("working")
        # Deliberate fixture startup delay, not production agent readiness inference.
        time.sleep(1)
        hc("send", sys.argv[3], "NODUS_CHILD_OK")
        emit("done")
    elif mode == "busy":
        emit("working")
        end = time.monotonic() + 5
        while time.monotonic() < end:
            sum(range(20000))
        emit("done")
    else:
        raise ValueError("unknown fixture mode")


class LiveHerdr(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if (os.environ.get("NODUS_SPIKE_SANDBOX") != "1" or os.getuid() == 0
                or os.environ.get("HC_SESSION") != "nodus-spike"
                or os.environ.get("HC_SOCKET") != SOCKET
                or os.environ.get("HOME") != "/work/home"
                or not Path("/hc").is_file()):
            raise RuntimeError("Refusing to run outside the isolated non-root spike")
        for forbidden in ("/home/lancious", "/root", "/etc/power-control-terminal",
                          "/var/run/docker.sock", "/run/user/1000/herdr-core"):
            if Path(forbidden).exists():
                raise RuntimeError("Host resource exposed in sandbox")
        routes = Path("/proc/net/route").read_text().splitlines()
        if len(routes) != 1:
            raise RuntimeError("Network routing is not isolated")
        cls.initial = hc("server", "start")
        if cls.initial["live"]:
            raise RuntimeError("Scratch state has running terminals")
        EVIDENCE["version"] = cls.initial["version"]
        EVIDENCE["uid"] = os.getuid()
        EVIDENCE["schema"] = hc("schema")["info"]
        EVIDENCE["credential_paths_hidden"] = True
        EVIDENCE["network_routes"] = 0

    @classmethod
    def tearDownClass(cls):
        EVIDENCE["cleanup"] = hc("server", "stop")
        Path("/work/evidence.json").write_text(json.dumps(EVIDENCE, indent=2) + "\n")

    def setUp(self):
        self.owned = []

    def tearDown(self):
        for address in reversed(self.owned):
            subprocess.run(["/hc", "kill", address], capture_output=True, timeout=5)
            subprocess.run(["/hc", "rm", address], capture_output=True, timeout=5)

    def launch(self, *argv):
        record = hc("run", "--bg", "--no-parent", "--no-notify", *argv)
        self.owned.append(record["address"])
        return record

    def test_01_handshake_inventory_permissions_unknown(self):
        terminal = self.launch("sleep", "30")
        with connect() as sock, sock.makefile("rb") as stream:
            hello = rpc(sock, stream, "hello", {"generation": 1, "framed": False})
            self.assertEqual(hello["generation"], 1)
            self.assertEqual(hello["version"], "0.1.18")
            inventory = rpc(sock, stream, "terminal.list", {"all": True}, call_id=2)
        current = next(t for t in inventory["terminals"] if t["address"] == terminal["address"])
        self.assertIsNone(current["status"])
        self.assertFalse(current["reported"])
        self.assertEqual(Path(SOCKET).stat().st_uid, os.getuid())
        self.assertEqual(Path(SOCKET).parent.stat().st_mode & 0o777, 0o700)
        EVIDENCE["unreported_status_is_null"] = True
        EVIDENCE["socket_parent_mode"] = "0700"
        EVIDENCE["hello_generation"] = hello["generation"]

    def test_02_explicit_status_events(self):
        sock, stream, snapshot = subscribe()
        try:
            terminal = self.launch("python3", __file__, "--fixture", "states")
            states = []
            sequences = []
            def done(message):
                p = message.get("params", {})
                if p.get("terminal") == terminal["address"] and p.get("type") == "status":
                    status = p.get("data", {}).get("status")
                    if status:
                        states.append(status["state"])
                        sequences.append(p["seq"])
                return "done" in states
            until(stream, done)
            self.assertEqual(states, ["idle", "working", "blocked", "error", "done"])
            self.assertEqual(sequences, sorted(set(sequences)))
            EVIDENCE["explicit_status_events"] = states
        finally:
            stream.close()
            sock.close()

    def test_03_viewer_disconnect_and_core_restart_preserve_pid(self):
        terminal = self.launch("sleep", "30")
        address = terminal["address"]
        pid = hc("get", address)["pid"]
        # Exercise actual framed attach, then disconnect without sending input.
        with connect() as sock, sock.makefile("rb") as stream:
            rpc(sock, stream, "hello", {"generation": 1, "framed": True})
            request = json.dumps({"jsonrpc": "2.0", "id": 2, "method": "terminal.attach",
                "params": {"terminal": address, "cols": 80, "rows": 24,
                           "observe": True, "history": 0}}).encode()
            sock.sendall(struct.pack("<IBI", 0, 0, len(request)) + request)
            header = stream.read(9)
            channel, kind, length = struct.unpack("<IBI", header)
            self.assertEqual(channel, 0)
            self.assertEqual(kind, 0)
            self.assertLessEqual(length, 262144)
            reply = json.loads(stream.read(length))
            self.assertIn("channel", reply["result"])
        after_detach = hc("get", address)
        self.assertEqual(after_detach["pid"], pid)
        self.assertEqual(after_detach["state"], "live")
        before_core = hc("server", "status")["pid"]
        hc("server", "restart")
        after_core = hc("server", "status")["pid"]
        self.assertNotEqual(before_core, after_core)
        sock, stream, snapshot = subscribe()
        stream.close()
        sock.close()
        after = next(t for t in snapshot["terminals"] if t["address"] == address)
        self.assertEqual(after["pid"], pid)
        self.assertEqual(after["state"], "live")
        EVIDENCE["continuity"] = {"same_terminal": True, "same_program_pid": True,
            "core_pid_changed": True, "framed_observer_disconnect": True,
            "windows_client": "not-tested", "host_reboot": "not-performed"}

    def test_04_native_child_report_and_bounded_wait(self):
        sock, stream, _ = subscribe()
        try:
            parent = self.launch("python3", __file__, "--fixture", "parent")
            until(stream, lambda m: m.get("params", {}).get("terminal") == parent["address"]
                  and (m.get("params", {}).get("data", {}).get("status") or {}).get("state") == "done")
            receipt = json.loads(Path("/work/receipt.json").read_text())
            self.assertTrue(receipt["received"])
            self.assertEqual(receipt["parent"], parent["address"])
            child = hc("get", receipt["child"])
            self.owned.append(child["address"])
            self.assertEqual(child["parent"], parent["address"])
            waited = receipt["wait"]
            self.assertTrue(waited["ended"])
            self.assertEqual(waited["reason"], "children")
            self.assertEqual(len(waited["children"]), 1)
            self.assertEqual(waited["children"][0]["terminal"], child["address"])
            self.assertTrue(waited["children"][0]["ended"])
            self.assertNotEqual(waited["children"][0]["reason"], "timeout")
            EVIDENCE["delegation"] = {"actual_hc_child_relation": True,
                "hc_send_received_by_parent": True, "hc_wait_children": receipt["wait"],
                "programs": "deterministic Python fixtures, not AI agents"}
        finally:
            stream.close()
            sock.close()

    def test_05_nonzero_exit_and_stop_do_not_mean_task_success(self):
        terminal = self.launch("sh", "-c", "exit 7")
        hc("wait", terminal["address"], "--timeout", "5")
        ended = hc("get", terminal["address"])
        self.assertEqual(ended["state"], "finished")
        self.assertEqual(ended["exit_code"], 7)
        self.assertIsNone(ended["status"])
        stopped = self.launch("sleep", "30")
        hc("kill", stopped["address"])
        self.assertEqual(hc("get", stopped["address"])["state"], "finished")
        EVIDENCE["failure_exit_code"] = ended["exit_code"]
        EVIDENCE["explicit_stop"] = True

    def test_07_real_core_to_safe_projection(self):
        from projection import Projection, ReadOnlyClient
        disabled = subprocess.run(['python3', '/src/projection.py'], capture_output=True, timeout=5)
        self.assertEqual((disabled.returncode, disabled.stdout, disabled.stderr), (0, b'', b''))
        plain = self.launch('--name', 'synthetic-private-name', 'sleep', '30')
        cli = subprocess.run(['python3', '/src/projection.py', '--enabled', '--socket', SOCKET],
                             capture_output=True, text=True, timeout=10)
        self.assertEqual(cli.returncode, 0, cli.stderr)
        view = json.loads(cli.stdout)
        self.assertEqual(view['connection'], 'online')
        self.assertGreaterEqual(view['counts']['unknown'], 1)
        self.assertNotIn('synthetic-private-name', cli.stdout)
        self.assertNotIn('/work', cli.stdout)
        projection = Projection()
        with ReadOnlyClient(SOCKET) as client:
            client.request('hello')
            snapshot = client.request('events.subscribe')
            projection.snapshot(snapshot['seq'], snapshot['terminals'])
            self.launch('python3', __file__, '--fixture', 'states')
            for _ in range(128):
                projection.consume(client.read_notification())
                if projection.view()['counts']['done']:
                    break
            else:
                self.fail('real status was not projected')
        self.assertFalse(projection.view()['needs_snapshot'])
        projection.offline()
        self.assertEqual(projection.view()['connection'], 'offline')
        with ReadOnlyClient(SOCKET) as client:
            client.request('hello')
            fresh = client.request('events.subscribe')
            projection.snapshot(fresh['seq'], fresh['terminals'])
        self.assertEqual(projection.view()['connection'], 'online')
        self.assertEqual(hc('get', plain['address'])['state'], 'live')
        EVIDENCE['projection'] = {'cli_disabled_no_output': True, 'real_inventory': True,
            'real_status_events': True, 'offline_and_resnapshot': True,
            'private_name_and_path_omitted': True, 'snapshot': projection.view()}

    def test_08_absent_core_does_not_autostart(self):
        hc('server', 'stop')
        missing = subprocess.run(['python3', '/src/projection.py', '--enabled', '--socket', SOCKET],
                                 capture_output=True, text=True, timeout=10)
        self.assertEqual(missing.returncode, 1)
        self.assertEqual(json.loads(missing.stdout), {'connection': 'offline'})
        self.assertEqual(missing.stderr, '')
        self.assertFalse(Path(SOCKET).exists())
        EVIDENCE['absent_core_no_autostart'] = True
        hc('server', 'start')  # scratch-only cleanup lifecycle, not adapter behavior

    def test_06_measured_resources(self):
        def sample(seconds):
            def read():
                info = hc("server", "status")
                pids = [info["pid"]] + [h["pid"] for h in info.get("holders", []) if "pid" in h]
                result = {}
                for pid in pids:
                    fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
                    result[pid] = (int(fields[11]) + int(fields[12]),
                                   int(fields[21]) * os.sysconf("SC_PAGE_SIZE") // 1024)
                return result
            before = read()
            start = time.monotonic()
            time.sleep(seconds)
            elapsed = time.monotonic() - start
            after = read()
            ticks = sum(after[p][0] - before[p][0] for p in before.keys() & after.keys())
            return {"sample_seconds": round(elapsed, 3), "rss_kib": sum(v[1] for v in after.values()),
                    "cpu_percent_one_core": round(100 * ticks / os.sysconf("SC_CLK_TCK") / elapsed, 3),
                    "process_count": len(after), "scope": "core and reported holders; excludes workload"}
        idle = sample(3)
        active = self.launch("python3", __file__, "--fixture", "busy")
        busy = sample(3)
        EVIDENCE["resources"] = {"idle": idle, "active": busy,
            "limitations": "short synthetic samples, not production overhead or peak measurements"}
        self.assertGreater(idle["rss_kib"], 0)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--fixture":
        fixture(sys.argv[2])
    else:
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(LiveHerdr)
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        EVIDENCE["tests"] = {"run": result.testsRun, "failures": len(result.failures),
                             "errors": len(result.errors), "skipped": len(result.skipped)}
        # Do not create /work or write anything when invoked outside the sandbox.
        if os.environ.get("NODUS_SPIKE_SANDBOX") == "1" and Path("/work").is_dir():
            Path("/work/evidence.json").write_text(json.dumps(EVIDENCE, indent=2) + "\n")
        sys.exit(not result.wasSuccessful())
