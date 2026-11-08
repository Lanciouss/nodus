"""Credential-free core -> collector -> owner HTTP proof, inside a fresh namespace only."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest

SOCKET = '/work/run/core.sock'
EVIDENCE = {'kind': 'isolated-backend-acceptance', 'providerCalls': False,
            'productionAccess': False, 'checks': {}, 'workerCliAccepted': False}


def guard():
    if not (os.getenv('NODUS_SPIKE_SANDBOX') == '1' and os.getenv('HC_SOCKET') == SOCKET
            and os.getenv('HC_SESSION') == 'nodus-spike' and os.getenv('HOME') == '/work/home'
            and os.getuid() > 0 and Path('/hc').is_file()):
        raise RuntimeError('Refusing execution outside the disposable test namespace')
    for path in ('/home/lancious', '/root', '/etc/power-control-terminal', '/run/docker.sock'):
        if Path(path).exists(): raise RuntimeError('Host path exposed to test namespace')
    if len(Path('/proc/net/route').read_text().splitlines()) != 1:
        raise RuntimeError('Test namespace has network routes')


def hc(*args):
    # CLI calls are test operations, never production collector capabilities.
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        result = subprocess.run(['prlimit', '--fsize=65536', '--', '/hc', *args],
            stdin=subprocess.DEVNULL, stdout=out, stderr=err, timeout=12)
        out.seek(0); raw = out.read(65537)
    if result.returncode or len(raw) > 65536:
        raise AssertionError('Scratch core command failed or exceeded its output bound')
    return json.loads(raw)


def fixture():
    print('SYNTHETIC_TEXT_MUST_NOT_CROSS', flush=True)
    for state, duration in (('working', 2), ('blocked', 7), ('done', 20)):
        print(f'\033]7501;state={state}\033\\', end='', flush=True)
        time.sleep(duration)


def collector_component():
    # This exercises Collector, not the guarded production CLI/service identity.
    from agent_hub_worker import Collector, _SignalStop, worker_lock
    stop = _SignalStop()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    with worker_lock('/work/run/snapshot.json'):
        Collector(SOCKET, '/work/run/snapshot.json').run(stop)


class RealBackend(unittest.TestCase):
    def test_real_core_projection_and_owner_boundary(self):
        import test_owner_http
        from agent_hub import SnapshotReader
        from agent_hub_worker import validate_identity
        initial = hc('server', 'start')
        self.addCleanup(self.stop_core)
        self.assertEqual(initial['version'], '0.1.18')
        self.assertFalse(initial['live'], 'Fresh scratch core must be empty')
        EVIDENCE.update(coreVersion=initial['version'], hostPathsHidden=True, networkRoutes=0)
        try:
            validate_identity()
        except ValueError:
            EVIDENCE['productionIdentityGuard'] = 'rejected-current-sandbox-groups'
        else:
            EVIDENCE['productionIdentityGuard'] = 'caller-has-primary-group-only'
        controller = test_owner_http.OwnerHttpTests('test_owner_routes_require_correct_authorization_and_session_can_use_existing_device_api')
        controller.setUp(); self.addCleanup(controller.tearDown)
        controller.server.agent_hub = SnapshotReader('/work/run/snapshot.json', os.getuid())
        _, owner = controller.setup_owner()
        token = owner['token']
        legacy = controller.state.pair(controller.state.issue_pair_code())
        self.assertEqual(controller.request('/v1/agent-hub', token=legacy['token'])[0], 403)
        worker = subprocess.Popen(['python3', '-B', __file__, '--collector'],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(self.stop_worker, worker)
        deadline = time.monotonic() + 5
        while not Path('/work/run/snapshot.json').exists() and time.monotonic() < deadline and worker.poll() is None:
            time.sleep(.05)
        self.assertIsNone(worker.poll())
        self.assertTrue(Path('/work/run/snapshot.json').is_file())
        hc('run', '--bg', '--no-parent', '--no-notify', 'sleep', '40')
        hc('run', '--bg', '--no-parent', '--no-notify', 'python3', __file__, '--fixture')
        deadline, observed, final = time.monotonic() + 25, set(), None
        while time.monotonic() < deadline:
            status, view = controller.request('/v1/agent-hub', token=token)
            self.assertEqual(status, 200)
            self.assertFalse(any(view['capabilities'].values()))
            self.assertNotIn('SYNTHETIC_TEXT', json.dumps(view))
            self.assertNotIn('/probe', json.dumps(view))
            observed.update(s['status'] for s in view['sessions'])
            if view['counts']['total'] == 2 and view['counts']['done'] == 1:
                final = view; break
            self.assertIsNone(worker.poll())
            time.sleep(.25)
        self.assertIsNotNone(final, 'No final explicit status reached owner HTTP within bound')
        status, feed = controller.request('/v1/agent-hub/events', token=token)
        self.assertEqual(status, 200)
        event_states = {e['status'] for e in feed['events'] if e['type'] == 'status'}
        # Overview is coalesced; accepted intermediate transitions belong in activity.
        self.assertTrue({'working', 'blocked', 'done'} <= event_states)
        self.assertEqual(final['counts']['unknown'], 1)
        self.assertNotIn('SYNTHETIC_TEXT', json.dumps(feed))
        EVIDENCE['checks'].update(ownerHttp=True, legacyDenied=True, metadataOnly=True,
            reportedStatuses=sorted(event_states), unknownPreserved=True,
            idleIntervalSurvived=True, finalSessionCount=2, directCollectorComponent=True)
        worker.terminate(); worker.wait(timeout=8)
        self.assertEqual(worker.returncode, 0)
        _, stopped = controller.request('/v1/agent-hub', token=token)
        self.assertEqual(stopped['connection'], 'offline')
        self.assertEqual(stopped['counts']['total'], 2)
        self.assertEqual(controller.request('/v1/devices', token=legacy['token'])[0], 200)
        EVIDENCE['checks'].update(cleanCollectorStop=True, offlineInventoryRetained=True, originalDeviceRoute=True)

    @staticmethod
    def stop_worker(worker):
        if worker.poll() is None:
            worker.terminate()
            try: worker.wait(timeout=8)
            except subprocess.TimeoutExpired:
                worker.kill(); worker.wait(timeout=3)

    @staticmethod
    def stop_core():
        result = hc('server', 'stop')
        EVIDENCE['checks']['scratchCoreStopped'] = result.get('stopped') is True


if __name__ == '__main__':
    guard()
    if '--fixture' in sys.argv: fixture()
    elif '--collector' in sys.argv: collector_component()
    else:
        result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(RealBackend))
        EVIDENCE['passed'] = result.wasSuccessful()
        Path('/work/evidence.json').write_text(json.dumps(EVIDENCE, indent=2) + '\n')
        raise SystemExit(0 if result.wasSuccessful() else 1)
