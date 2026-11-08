"""Agent Hub HTTP tests use ephemeral local controllers, never installed state."""
import json
import sys
import unittest
from typing import Any
import test_owner_http


class HubHttpTests(unittest.TestCase):
    state: Any
    server: Any
    tmp: Any
    base: str
    setUp = test_owner_http.OwnerHttpTests.setUp
    tearDown = test_owner_http.OwnerHttpTests.tearDown
    request = test_owner_http.OwnerHttpTests.request
    setup_owner = test_owner_http.OwnerHttpTests.setup_owner

    def test_disabled_hub_is_owner_only_without_worker_or_core_import(self):
        imports = set(sys.modules)
        self.assertEqual(self.request('/v1/agent-hub')[0], 401)
        legacy = self.state.pair(self.state.issue_pair_code())
        self.assertEqual(self.request('/v1/agent-hub', token=legacy['token'])[0], 403)
        _, owner = self.setup_owner()
        status, view = self.request('/v1/agent-hub', token=owner['token'])
        self.assertEqual(status, 200)
        self.assertEqual(view['connection'], 'disabled')
        self.assertEqual(view['sessions'], [])
        self.assertEqual(view['capabilities'], {'start': False, 'send': False, 'stop': False, 'approve': False})
        self.assertEqual(self.request('/v1/devices', token=owner['token'])[0], 200)
        self.assertNotIn('agent_hub_worker', set(sys.modules) - imports)
        self.assertNotIn('herdr_readonly', set(sys.modules) - imports)

    def test_owner_poll_feed_validates_cursor_and_auth_on_every_read(self):
        import os
        import time
        from pathlib import Path
        from urllib.request import Request, urlopen
        from agent_hub import SnapshotReader
        from test_agent_hub import sample
        value = sample()
        path = Path(self.tmp.name) / 'snapshot.json'
        path.write_text(json.dumps(value)); path.chmod(0o600)
        self.server.agent_hub = SnapshotReader(str(path), os.getuid())
        _, owner = self.setup_owner()
        token = owner['token']
        self.assertEqual(self.request('/v1/agent-hub', token=token)[1]['connection'], 'online')
        status, feed = self.request('/v1/agent-hub/events', token=token)
        self.assertEqual(status, 200)
        self.assertTrue(feed['reset'])
        self.assertEqual(feed['events'], value['events'])
        prefix = '/v1/agent-hub/events?generation=' + value['generation']
        self.assertEqual(self.request(prefix + '&cursor=1', token=token)[1]['events'], [])
        self.assertFalse(self.request(prefix + '&cursor=1', token=token)[1]['reset'])
        self.assertTrue(self.request(prefix + '&cursor=2', token=token)[1]['reset'])
        for suffix in ('?cursor=1', '?generation=bad&cursor=1', '?command=SECRET', '?cursor=-1',
                       '?generation=' + value['generation'] + '&cursor=01',
                       '?generation=' + value['generation'] + '&cursor=1&cursor=1'):
            self.assertEqual(self.request('/v1/agent-hub/events' + suffix, token=token)[0], 400)
        self.assertEqual(self.request('/v1/agent-hub?socket=SECRET', token=token)[0], 400)
        self.assertEqual(self.request('/v1/agent-hub', {}, token)[0], 405)
        self.assertEqual(self.request('/v1/agent-hub/start', {}, token)[0], 404)
        request = Request(self.base + '/v1/agent-hub/events', headers={'Authorization': 'Bearer ' + token})
        with urlopen(request, timeout=4) as response:
            self.assertEqual(response.headers['Cache-Control'], 'no-store')
            self.assertLess(len(response.read()), 65536)
        legacy = self.state.pair(self.state.issue_pair_code())
        self.assertEqual(self.request('/v1/agent-hub/events', token=legacy['token'])[0], 403)
        with self.state.transaction():
            self.state.value['ownerSessions'][owner['tokenId']]['expiresAt'] = time.time() - 1
            self.state.save()
        self.assertEqual(self.request('/v1/agent-hub/events', token=token)[0], 401)
        self.assertEqual(self.request('/v1/agent-hub', token=token)[0], 401)

    def test_non_get_methods_and_logs_do_not_expose_caller_input(self):
        import contextlib
        import http.client
        import io
        _, owner = self.setup_owner()
        logs = io.StringIO()
        with contextlib.redirect_stdout(logs):
            self.request('/v1/agent-hub?token=SECRET-PATH-TOKEN', token=owner['token'])
            for method in ('HEAD', 'PUT', 'PATCH', 'DELETE', 'OPTIONS'):
                connection = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=4)
                self.addCleanup(connection.close)
                connection.request(method, '/v1/agent-hub', headers={'Authorization': 'Bearer ' + owner['token']})
                reply = connection.getresponse()
                self.assertEqual(reply.status, 405)
                self.assertEqual(reply.getheader('Cache-Control'), 'no-store')
                reply.read(); connection.close()
        self.assertNotIn('SECRET', logs.getvalue())

    def _assert_malformed_target_response(self, method):
        import contextlib
        import io
        import socket
        self.assertIsNone(self.server.agent_hub)
        marker = 'REVIEW-MARKER-6f8d2a'
        for target in ('http://[invalid/v1/pair',
                       'http://[invalid/v1/agent-hub/SECRET-PATH?token=SECRET-TOKEN',
                       f'http://[{marker}]/v1/agent-hub',
                       f'http://[{marker}/v1/agent-hub'):
            with self.subTest(method=method, target=target):
                logs, errors = io.StringIO(), io.StringIO()
                health = None
                with contextlib.redirect_stdout(logs), contextlib.redirect_stderr(errors):
                    with socket.create_connection(('127.0.0.1', self.server.server_port), timeout=4) as client:
                        client.sendall((method + ' ' + target + ' HTTP/1.0\r\n'
                                        'Content-Type: application/json\r\n'
                                        'Content-Length: 2\r\n\r\n{}').encode())
                        chunks = []
                        while chunk := client.recv(4096):
                            chunks.append(chunk)
                        raw = b''.join(chunks)
                    # EOF can precede slot release; wait for the actual worker cleanup.
                    recovered = self.server._request_slots.acquire(timeout=3)
                    if recovered:
                        self.server._request_slots.release()
                        health = self.request('/v1/health')
                        self.assertTrue(self.server._request_slots.acquire(timeout=3),
                                        'health request did not release the worker slot')
                        self.server._request_slots.release()
                self.assertTrue(recovered, 'malformed request leaked the only worker slot')
                self.assertEqual(health, (200, {'apiVersion': 1}))
                self.assertTrue(raw.startswith(b'HTTP/1.0 400 '), repr(raw))
                headers, body = raw.split(b'\r\n\r\n', 1)
                self.assertIn(b'Cache-Control: no-store', headers)
                self.assertNotIn(marker, raw.decode() + logs.getvalue() + errors.getvalue())
                if method == 'HEAD':
                    self.assertEqual(body, b'')
                else:
                    self.assertEqual(json.loads(body)['error'],
                                     {'code': 'invalid_input', 'message': 'Invalid request target.'})
                self.assertNotIn('SECRET', raw.decode() + logs.getvalue() + errors.getvalue())
                self.assertEqual(errors.getvalue(), '')

    def test_malformed_post_target_returns_400_and_releases_worker_slot(self):
        import threading
        self.server._request_slots = threading.BoundedSemaphore(1)
        self._assert_malformed_target_response('POST')

    def test_malformed_unsupported_targets_return_400_and_release_worker_slot(self):
        import threading
        self.server._request_slots = threading.BoundedSemaphore(1)
        for method in ('HEAD', 'PUT', 'PATCH', 'DELETE', 'OPTIONS'):
            self._assert_malformed_target_response(method)

    def test_configured_missing_module_state_does_not_break_controller_start(self):
        from api import ApiServer
        from test_api import FakeAdapter
        import inspect
        self.assertIn('agent_hub_config', inspect.signature(ApiServer).parameters)
        extra = ApiServer(('127.0.0.1', 0), FakeAdapter(), self.state, agent_hub_config='/missing/config')
        try:
            self.assertEqual(extra.agent_hub.view()['connection'], 'unconfigured')
            self.assertEqual(extra.adapter.list_devices(), self.server.adapter.list_devices())
        finally:
            extra.server_close()

    def test_missing_optional_code_does_not_prevent_controller_start(self):
        from api import ApiServer
        from test_api import FakeAdapter
        from unittest.mock import patch
        with patch.dict(sys.modules, {'agent_hub': None}):
            extra = ApiServer(('127.0.0.1', 0), FakeAdapter(), self.state, agent_hub_config='/missing/config')
            try:
                self.assertEqual(extra.adapter.list_devices(), self.server.adapter.list_devices())
            finally:
                extra.server_close()

    def _assert_freshness_after_final_lock(self, endpoint):
        import os
        import threading
        import time
        from concurrent.futures import ThreadPoolExecutor
        from contextlib import contextmanager
        from pathlib import Path
        from unittest.mock import patch
        from agent_hub import SnapshotReader
        from test_agent_hub import sample
        _, owner = self.setup_owner()
        path = Path(self.tmp.name) / 'snapshot.json'
        reader = SnapshotReader(str(path), os.getuid())
        self.server.agent_hub = reader
        for threshold in ('publication', 'observation'):
            with self.subTest(threshold=threshold):
                now = time.time()
                value = sample()
                value['publishedAt'] = now - 29.5 if threshold == 'publication' else now
                value['observedAt'] = value['publishedAt'] if threshold == 'publication' else now - 44.5
                value['sessions'][0]['observedAt'] = value['observedAt']
                value['events'][0]['observedAt'] = value['observedAt']
                path.write_text(json.dumps(value)); path.chmod(0o600)
                read_done, return_read, final_lock = (threading.Event() for _ in range(3))
                original_read, original_transaction = reader.read, self.state.transaction
                transactions = 0

                def read_snapshot():
                    self.assertFalse(self.state.lock._is_owned(), 'snapshot I/O holds controller lock')
                    snapshot = original_read()
                    read_done.set()
                    self.assertTrue(return_read.wait(3), 'snapshot read was not released')
                    return snapshot

                @contextmanager
                def transaction():
                    nonlocal transactions
                    transactions += 1
                    if transactions == 2:
                        final_lock.set()
                    with original_transaction():
                        yield

                with patch('agent_hub.time.time', return_value=now) as clock, \
                     patch.object(reader, 'read', side_effect=read_snapshot) as read, \
                     patch.object(self.state, 'transaction', transaction), \
                     ThreadPoolExecutor(max_workers=1) as pool:
                    pending = pool.submit(self.request, endpoint, token=owner['token'])
                    try:
                        self.assertTrue(read_done.wait(3), 'snapshot read did not complete')
                        # A later publication must not replace this request's captured snapshot.
                        replacement = sample(); replacement['generation'] = 'c' * 32
                        path.write_text(json.dumps(replacement))
                        with self.state.lock:
                            return_read.set()
                            self.assertTrue(final_lock.wait(3), 'reply did not reach final lock')
                            clock.return_value = now + 1
                    finally:
                        return_read.set()
                    status, body = pending.result(timeout=4)
                    read.assert_called_once_with()
                self.assertEqual(status, 200)
                self.assertEqual(body['generation'], value['generation'])
                self.assertEqual(body['connection'], 'stale')
                self.assertTrue(body['stale'])
                key = 'events' if endpoint.endswith('/events') else 'sessions'
                self.assertEqual(body[key], value[key])

    def test_overview_freshness_is_computed_after_final_lock(self):
        self._assert_freshness_after_final_lock('/v1/agent-hub')

    def test_events_freshness_is_computed_after_final_lock(self):
        self._assert_freshness_after_final_lock('/v1/agent-hub/events')

    def _assert_revocation_during_snapshot_read(self, endpoint):
        import os
        from pathlib import Path
        from unittest.mock import patch
        from agent_hub import SnapshotReader
        from test_agent_hub import sample
        _, owner = self.setup_owner()
        path = Path(self.tmp.name) / 'snapshot.json'
        path.write_text(json.dumps(sample())); path.chmod(0o600)
        reader = SnapshotReader(str(path), os.getuid())
        self.server.agent_hub = reader
        original = reader.read
        def revoke_during_read():
            snapshot = original()
            with self.state.transaction():
                del self.state.value['tokens'][owner['tokenId']]
                self.state.save()
            return snapshot
        with patch.object(reader, 'read', side_effect=revoke_during_read):
            status, body = self.request(endpoint, token=owner['token'])
        self.assertEqual(status, 401)
        self.assertEqual(set(body), {'error'})
        self.assertNotIn('b' * 64, json.dumps(body))

    def test_revocation_during_snapshot_read_prevents_private_reply(self):
        self._assert_revocation_during_snapshot_read('/v1/agent-hub/events')

    def test_revocation_during_snapshot_read_prevents_private_overview(self):
        self._assert_revocation_during_snapshot_read('/v1/agent-hub')

    def test_private_feed_never_writes_controller_notifications_or_publishes(self):
        import os
        from pathlib import Path
        from unittest.mock import patch
        from agent_hub import SnapshotReader
        from test_agent_hub import sample
        _, owner = self.setup_owner()
        path = Path(self.tmp.name) / 'snapshot.json'
        path.write_text(json.dumps(sample())); path.chmod(0o600)
        self.server.agent_hub = SnapshotReader(str(path), os.getuid())
        before = self.state.path.read_bytes()
        with patch('api.publish_ntfy', side_effect=AssertionError('external publication')):
            for _ in range(3):
                status, feed = self.request('/v1/agent-hub/events', token=owner['token'])
                self.assertEqual(status, 200)
                self.assertEqual(len(feed['events']), 1)
        self.assertEqual(before, self.state.path.read_bytes())


if __name__ == '__main__':
    unittest.main()
