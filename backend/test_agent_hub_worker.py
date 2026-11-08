"""Collector tests use a fake private Unix socket; no installed core access."""
import importlib
import json
import os
from pathlib import Path
import select
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from test_agent_hub import sample


def _signal_shutdown_fixture(path, signame, phase):
    """Run real main/waits/signals in a disposable child, never a real core."""
    import agent_hub_worker as mod

    sig = getattr(signal, signame)
    previous = {s: signal.getsignal(s) for s in (signal.SIGINT, signal.SIGTERM)}
    config = {'enabled': True, 'socketPath': '/unused', 'snapshotPath': path}
    injected = False
    clients = []
    local, peer = socket.socketpair()
    if phase == 'active':
        peer.sendall(b'{"jsonrpc":"2.0","method":"heartbeat","params":{"seq":0}}\n')

    def request(client, method, params=None):
        if method == 'hello':
            clients.append(client)
            client._socket = local
            if phase == 'backoff':
                raise mod.SpikeError('offline')
            return {}
        assert method == 'events.subscribe'
        client._subscribed = True
        return {'seq': 0, 'terminals': []}

    def inject(frame, event, arg):
        nonlocal injected
        if injected:
            return
        if phase == 'quiet':
            ready = event == 'c_return' and arg is select.select
        else:
            # Condition.__enter__ has acquired Event.wait's non-reentrant lock.
            ready = (event == 'return' and frame.f_code is threading.Condition.__enter__.__code__
                     and frame.f_back.f_code is threading.Event.wait.__code__
                     and frame.f_locals['self']._lock.locked())
        if not ready:
            return
        caller = frame
        while caller is not None and caller.f_code is not mod.Collector.run.__code__:
            caller = caller.f_back
        if caller is None:
            return
        assert json.loads(Path(path).read_text())['connection'] == (
            'offline' if phase == 'backoff' else 'online')
        injected = True
        print('signal-injected', flush=True)
        os.kill(os.getpid(), sig)

    try:
        with patch.object(mod, 'load_worker_config', return_value=config), \
                patch.object(mod, 'validate_identity'), \
                patch.object(mod.ReadOnlyClient, 'request', request):
            sys.setprofile(inject)
            try:
                result = mod.main(['--config', '/unused'])
            finally:
                sys.setprofile(None)
        assert injected, 'fixture did not reach the real worker wait'
        assert result == 0
        assert local.fileno() == -1, 'collector did not close its transport'
        assert clients and all(c._socket is None and not c._subscribed for c in clients)
        assert all(signal.getsignal(s) == handler for s, handler in previous.items())
        with mod.worker_lock(path):  # main must release the singleton lock.
            pass
        assert json.loads(Path(path).read_text())['connection'] == 'offline'
        print('shutdown-clean', flush=True)
    finally:
        local.close()
        peer.close()


class WorkerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'snapshot.json'

    def module(self):
        self.assertTrue(Path(__file__).with_name('agent_hub_worker.py').exists(), 'unprivileged worker missing')
        return importlib.import_module('agent_hub_worker')

    def test_atomic_publication_is_private_and_preserves_old_on_failure(self):
        mod = self.module()
        from agent_hub import SnapshotReader
        value = sample()
        mod.publish(str(self.path), value)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        reader = SnapshotReader(str(self.path), os.getuid())
        self.assertEqual(reader.view()['generation'], value['generation'])
        before = self.path.read_bytes()
        with patch.object(mod.os, 'replace', side_effect=OSError('SECRET')):
            with self.assertRaises(OSError):
                mod.publish(str(self.path), sample())
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
        bad = sample(); bad['secret'] = 'SECRET'
        with self.assertRaises(ValueError):
            mod.publish(str(self.path), bad)
        self.assertEqual(self.path.read_bytes(), before)

    def test_real_unix_transport_publishes_only_metadata_and_explicit_status(self):
        mod = self.module()
        self.assertTrue(hasattr(mod, 'Collector'), 'collector missing')
        from agent_hub import SnapshotReader
        from test_herdr_readonly import UnixStub, hello, notification, terminal
        record = terminal(status=None)
        record.update(title='SECRET', cwd='/SECRET', argv=['SECRET'], text='SECRET')
        notices = [notification(8, data={'status': {'state': 'blocked', 'message': 'SECRET'}}),
                   notification(9, 'finished', data={'exit_code': 0})]
        def handler(request):
            if request['method'] == 'hello':
                return hello()
            reply = {'jsonrpc': '2.0', 'id': request['id'], 'result': {'seq': 7, 'terminals': [record]}}
            return b''.join(json.dumps(item).encode() + b'\n' for item in [reply] + notices)
        with UnixStub(handler) as core:
            collector = mod.Collector(core.path, str(self.path))
            self.addCleanup(collector.close)
            collector.connect()
            reader = SnapshotReader(str(self.path), os.getuid())
            self.assertEqual(reader.view()['sessions'][0]['status'], 'unknown')
            collector.step()
            self.assertEqual(collector.snapshot()['sessions'][0]['status'], 'blocked')
            collector.step()
            value = collector.snapshot()
            mod.publish(str(self.path), value)
            self.assertEqual(reader.view()['sessions'][0]['status'], 'blocked')
            self.assertEqual(reader.view()['sessions'][0]['lifecycle'], 'finished')
            self.assertEqual(reader.response(True)['events'][-1]['type'], 'finished')
            self.assertNotIn('SECRET', self.path.read_text())
            self.assertNotIn('SECRET', repr(collector.__dict__))
            collector.close()
        self.assertEqual([r['method'] for r in core.requests], ['hello', 'events.subscribe'])
        self.assertEqual(core.requests[0]['params'], {'generation': 1, 'framed': False})
        self.assertEqual(core.requests[1]['params'], {'labels': {}})

    def test_resnapshot_rotates_identity_gaps_fail_closed_and_events_are_bounded(self):
        mod = self.module()
        from agent_hub import SnapshotReader, validate_snapshot
        from test_herdr_readonly import notification, terminal
        collector = mod.Collector('/unused', str(self.path))
        self.assertTrue(hasattr(collector, 'resnapshot'), 'reconnect reset missing')
        collector.resnapshot(0, [terminal()])
        first = collector.snapshot()
        collector.observe(notification(1))
        collector.observe(notification(2))  # repeated status, not new attention
        self.assertEqual(collector.snapshot()['cursor'], 1)
        for seq in range(3, 43):
            collector.observe(notification(seq, data={'status': {'state': 'blocked' if seq % 2 else 'working'}}))
        value = validate_snapshot(collector.snapshot())
        self.assertEqual(len(value['events']), 32)
        self.assertTrue(value['eventsTruncated'])
        mod.publish(str(self.path), value)
        query = 'generation=' + value['generation'] + '&cursor=0'
        self.assertTrue(SnapshotReader(str(self.path), os.getuid()).response(True, query)['reset'])
        with self.assertRaises(mod.SpikeError):
            collector.observe(notification(99))
        self.assertEqual(collector.snapshot()['connection'], 'offline')
        collector.resnapshot(0, [terminal()])
        second = collector.snapshot()
        self.assertNotEqual(first['generation'], second['generation'])
        self.assertNotEqual(first['sessions'][0]['id'], second['sessions'][0]['id'])
        self.assertEqual(second['events'], [])
        collector.observe({'jsonrpc': '2.0', 'method': 'missed', 'params': {'seq': 100, 'terminals': []}})
        self.assertNotEqual(second['generation'], collector.snapshot()['generation'])
        self.assertEqual(collector.snapshot()['sessions'], [])

    def test_idle_wait_exceeds_rpc_deadline_but_is_cancellable_and_bounded(self):
        mod = self.module()
        client = mod.ReadOnlyClient('/unused')
        self.assertTrue(hasattr(client, 'wait_ready'), 'idle follower missing')
        local, peer = socket.socketpair()
        self.addCleanup(peer.close); self.addCleanup(client.close)
        client._socket, client._subscribed = local, True
        stop = threading.Event()
        timer = threading.Timer(5.1, lambda: peer.sendall(b'{"jsonrpc":"2.0","method":"heartbeat","params":{"seq":0}}\n'))
        timer.start(); self.addCleanup(timer.join)
        started = time.monotonic()
        self.assertTrue(client.wait_ready(stop, idle_timeout=6))
        self.assertGreater(time.monotonic() - started, 5)
        self.assertEqual(client.read_notification()['method'], 'heartbeat')
        with self.assertRaises(mod.SpikeError):
            client.wait_ready(stop, idle_timeout=0.03)
        stop.set()
        self.assertFalse(client.wait_ready(stop))

    def test_worker_reconnects_resnapshots_and_stops_without_commands(self):
        mod = self.module()
        self.assertTrue(hasattr(mod.Collector, 'run'), 'worker lifecycle missing')
        from agent_hub import SnapshotReader
        from test_herdr_readonly import hello, terminal
        core_path = str(self.path.parent / 'core.sock')
        listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        listener.bind(core_path); listener.listen(2); listener.settimeout(4)
        drop, done, stop = threading.Event(), threading.Event(), threading.Event()
        requests, errors = [], []
        def core():
            try:
                for seq, address, gate in [(10, 't7', drop), (0, 't8', done)]:
                    conn, _ = listener.accept()
                    with conn, conn.makefile('rb') as stream:
                        conn.settimeout(3)
                        for _ in range(2):
                            request = json.loads(stream.readline(4096)); requests.append(request['method'])
                            result = hello() if request['method'] == 'hello' else {'seq': seq, 'terminals': [terminal(address)]}
                            conn.sendall(json.dumps({'jsonrpc': '2.0', 'id': request['id'], 'result': result}).encode() + b'\n')
                        gate.wait(4)
            except Exception as exc:
                errors.append(type(exc).__name__)
        collector = mod.Collector(core_path, str(self.path))
        server = threading.Thread(target=core)
        worker = threading.Thread(target=collector.run, args=(stop,))
        server.start(); worker.start()
        reader = SnapshotReader(str(self.path), os.getuid())
        def wait_for(predicate):
            deadline = time.monotonic() + 4
            while time.monotonic() < deadline:
                view = reader.view()
                if predicate(view): return view
                time.sleep(0.02)
            self.fail('fixture lifecycle timed out')
        try:
            first = wait_for(lambda v: v['connection'] == 'online')
            drop.set()
            second = wait_for(lambda v: v['connection'] == 'online' and v['generation'] != first['generation'])
            self.assertNotEqual(first['sessions'][0]['id'], second['sessions'][0]['id'])
            self.assertEqual(second['cursor'], 0)
        finally:
            stop.set(); done.set(); drop.set()
            worker.join(6); server.join(5); listener.close(); collector.close()
        self.assertFalse(worker.is_alive()); self.assertFalse(server.is_alive())
        self.assertEqual(errors, [])
        self.assertEqual(requests, ['hello', 'events.subscribe'] * 2)
        self.assertEqual(reader.view()['connection'], 'offline')

    def test_missing_core_retries_have_exponential_bounded_backoff(self):
        mod = self.module()
        self.assertTrue(hasattr(mod.Collector, 'run'), 'worker lifecycle missing')
        waits = []
        class Stop:
            def is_set(self): return len(waits) >= 6
            def wait(self, delay):
                waits.append(delay)
                return self.is_set()
        collector = mod.Collector(str(self.path.parent / 'absent.sock'), str(self.path))
        collector.run(Stop())
        self.assertEqual(waits, [1, 2, 4, 8, 16, 30])
        self.assertEqual(json.loads(self.path.read_text())['connection'], 'offline')

    def test_main_signals_interrupt_real_waits_and_release_resources(self):
        code = ('import sys; from test_agent_hub_worker import _signal_shutdown_fixture; '
                '_signal_shutdown_fixture(*sys.argv[1:])')
        for signame in ('SIGTERM', 'SIGINT'):
            for phase in ('active', 'backoff', 'quiet'):
                with self.subTest(signal=signame, phase=phase):
                    try:
                        result = subprocess.run(
                            [sys.executable, '-B', '-W', 'error::ResourceWarning', '-c', code,
                             str(self.path), signame, phase],
                            cwd=Path(__file__).resolve().parent,
                            capture_output=True, text=True, timeout=2)
                    except subprocess.TimeoutExpired as exc:
                        self.assertIn(b'signal-injected', exc.stdout or b'')
                        self.fail(f'main() deadlocked after {signame} during {phase} wait')
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stderr, '')
                    self.assertEqual(result.stdout.splitlines(), ['signal-injected', 'shutdown-clean'])
                    self.assertEqual(json.loads(self.path.read_text())['connection'], 'offline')
                    self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
                    self.assertEqual(sorted(p.name for p in self.path.parent.iterdir()),
                                     ['snapshot.json', 'snapshot.json.lock'])

    def test_signal_stop_preserves_wait_timeout_and_already_stopped_semantics(self):
        stop = self.module()._SignalStop()
        self.assertFalse(stop.is_set())
        self.assertFalse(stop.wait(0))
        started = time.monotonic()
        self.assertFalse(stop.wait(0.03))
        self.assertGreaterEqual(time.monotonic() - started, 0.03)
        stop.set()
        stop.set()
        self.assertTrue(stop.is_set())
        with patch.object(stop._waiter, 'wait', side_effect=AssertionError('stopped wait blocked')):
            self.assertTrue(stop.wait(30))

    def test_worker_cli_disabled_check_and_identity_are_offline_and_strict(self):
        mod = self.module()
        self.assertTrue(hasattr(mod, 'main'), 'worker entrypoint missing')
        with patch.object(mod.os, 'open', side_effect=AssertionError('disabled I/O')):
            self.assertEqual(mod.main([]), 0)
        config = self.path.with_name('worker.json')
        def write(value):
            config.write_text(json.dumps(value)); config.chmod(0o600)
        write({'enabled': False})
        self.assertEqual(mod.main(['--config', str(config)]), 0)
        valid = {'enabled': True, 'socketPath': str(self.path.parent / 'core.sock'), 'snapshotPath': str(self.path)}
        write(valid)
        with patch.object(mod, 'validate_identity'), patch.object(mod.ReadOnlyClient, '_connect', side_effect=AssertionError('check connected')):
            self.assertEqual(mod.main(['--config', str(config), '--check']), 0)
            self.assertFalse(self.path.exists())
            for key, value in [('enabled', 1), ('socketPath', 'relative'), ('command', 'SECRET'), ('snapshotPath', valid['socketPath'])]:
                bad = dict(valid); bad[key] = value; write(bad)
                self.assertEqual(mod.main(['--config', str(config), '--check']), 1)
        with patch.object(mod.os, 'getuid', return_value=0), patch.object(mod.os, 'geteuid', return_value=0):
            with self.assertRaises(ValueError): mod.validate_identity()
        with patch.object(mod.os, 'getuid', return_value=1001), patch.object(mod.os, 'geteuid', return_value=1001), patch.object(mod.os, 'getgid', return_value=1001), patch.object(mod.os, 'getegid', return_value=1001):
            with patch.object(mod.os, 'getgroups', return_value=[1001, 27]):
                with self.assertRaises(ValueError): mod.validate_identity()
            with patch.object(mod.os, 'getgroups', return_value=[1001]):
                mod.validate_identity()

    def test_worker_singleton_lock_is_nonblocking_private_and_released(self):
        mod = self.module()
        self.assertTrue(hasattr(mod, 'worker_lock'), 'singleton lock missing')
        with mod.worker_lock(str(self.path)):
            with self.assertRaises(BlockingIOError):
                with mod.worker_lock(str(self.path)): pass
        with mod.worker_lock(str(self.path)): pass
        lock = self.path.with_name('snapshot.json.lock')
        self.assertEqual(lock.stat().st_mode & 0o777, 0o600)
        lock.unlink(); lock.symlink_to(self.path)
        with self.assertRaises(OSError):
            with mod.worker_lock(str(self.path)): pass

    def test_optional_service_template_has_no_install_or_privileged_runtime(self):
        unit = Path(__file__).with_name('nodus-agent-hub-worker.service')
        self.assertTrue(unit.exists(), 'optional service template missing')
        text = unit.read_text()
        for setting in ('User=nodus-agent', 'Group=nodus-agent', 'NoNewPrivileges=yes',
                        'ProtectSystem=strict', 'ProtectHome=yes', 'PrivateDevices=yes',
                        'RestrictAddressFamilies=AF_UNIX', 'MemoryMax=64M', 'CPUQuota=5%',
                        'TasksMax=4', 'LimitNOFILE=32', 'UMask=0077', 'CapabilityBoundingSet=',
                        'RuntimeDirectoryMode=0700', 'TimeoutStopSec=10'):
            self.assertIn(setting, text)
        self.assertNotIn('[Install]', text)
        self.assertNotIn('sudo ', text)
        self.assertNotIn('herdr-core ', text)
        self.assertIn('agent_hub_worker.py --config /var/lib/nodus-agent-hub/worker.json', text)

    def test_concurrent_reader_sees_complete_old_then_new_publication(self):
        mod = self.module()
        from agent_hub import SnapshotReader
        first = sample(); second = sample(); second['generation'] = 'c' * 32
        mod.publish(str(self.path), first)
        entered, release = threading.Event(), threading.Event()
        real_replace = mod.os.replace
        errors = []
        def pause_replace(*args, **kwargs):
            entered.set()
            if not release.wait(3): raise TimeoutError()
            return real_replace(*args, **kwargs)
        def writer():
            try: mod.publish(str(self.path), second)
            except Exception as exc: errors.append(type(exc).__name__)
        reader = SnapshotReader(str(self.path), os.getuid())
        with patch.object(mod.os, 'replace', pause_replace):
            thread = threading.Thread(target=writer); thread.start()
            try:
                self.assertTrue(entered.wait(2))
                self.assertEqual(reader.view()['generation'], first['generation'])
            finally:
                release.set(); thread.join(3)
        self.assertEqual(errors, [])
        self.assertFalse(thread.is_alive())
        self.assertEqual(reader.view()['generation'], second['generation'])


if __name__ == '__main__':
    unittest.main()
