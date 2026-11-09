"""Loopback HTTP and real ApiState persistence; never production services."""
from typing import Any
import unittest
from unittest.mock import patch
import test_owner_http
from api import ApiState

ROOT = '/v1/ai-review-queue'
NOW = 1800000000000

class ReviewQueueHttpTests(unittest.TestCase):
    state: Any
    server: Any
    base: str

    def setUp(self):
        test_owner_http.OwnerHttpTests.setUp(self)  # pyright: ignore[reportArgumentType]
        clock = patch('ai_review_queue.now_ms', return_value=NOW)
        clock.start()
        self.addCleanup(clock.stop)
    tearDown = test_owner_http.OwnerHttpTests.tearDown
    request = test_owner_http.OwnerHttpTests.request
    setup_owner = test_owner_http.OwnerHttpTests.setup_owner

    def intent(self, **changes):
        return dict(dict(id='review-1', deviceId='hub', deviceRevision=1, workspaceRevision=1,
                         dueAt=NOW + 1000, prompt='Private review only.'), **changes)

    def test_create_list_survives_new_api_state(self):
        _, owner = self.setup_owner()
        body = self.intent()
        status, created = self.request(ROOT, body, owner['token'])
        self.assertEqual(status, 200)
        self.assertEqual(created['record']['prompt'], body['prompt'])
        self.assertEqual(created['record']['state'], 'scheduled')
        self.server.state = ApiState(self.state.path)
        status, listed = self.request(ROOT, token=owner['token'])
        self.assertEqual(status, 200)
        self.assertEqual(listed['records'], [created['record']])
        self.assertEqual(listed['schemaVersion'], 1)
        self.assertEqual(listed['controllerId'], self.state.value['controllerId'])
        self.assertIn('aiReviewQueue', self.server.state.value)

    def test_lifecycle_retries_and_due_boundary_are_durable(self):
        _, owner = self.setup_owner()
        token, body = owner['token'], self.intent()
        status, created = self.request(ROOT, body, token)
        self.assertEqual(status, 200)
        before = self.state.path.read_bytes()
        self.assertEqual(self.request(ROOT, body, token), (200, created))
        self.assertEqual(self.state.path.read_bytes(), before)
        self.assertEqual(self.request(ROOT, {**body, 'prompt': 'changed'}, token)[0], 409)
        target = ROOT + '/review-1'
        self.assertEqual(self.request(target + '/acknowledge', {}, token)[0], 409)
        self.assertEqual(self.state.path.read_bytes(), before)
        with patch('ai_review_queue.now_ms', return_value=NOW + 1000):
            self.assertEqual(self.request(ROOT, token=token)[1]['records'][0]['state'], 'due')
            self.assertEqual(self.state.path.read_bytes(), before)
            status, acknowledged = self.request(target + '/acknowledge', {}, token)
            self.assertEqual(status, 200)
            self.assertEqual(acknowledged['record']['state'], 'acknowledged')
        self.server.state = ApiState(self.state.path)
        before = self.state.path.read_bytes()
        self.assertEqual(self.request(target + '/acknowledge', {}, token), (200, acknowledged))
        self.assertEqual(self.request(ROOT, body, token), (200, acknowledged))
        self.assertEqual(self.request(target + '/cancel', {}, token)[0], 409)
        self.assertEqual(self.state.path.read_bytes(), before)
        second = {**body, 'id': 'review-2'}
        self.assertEqual(self.request(ROOT, second, token)[0], 200)
        target = ROOT + '/review-2'
        status, canceled = self.request(target + '/cancel', {}, token)
        self.assertEqual(status, 200)
        self.assertEqual(canceled['record']['state'], 'canceled')
        self.server.state = ApiState(self.state.path)
        before = self.state.path.read_bytes()
        self.assertEqual(self.request(target + '/cancel', {}, token), (200, canceled))
        self.assertEqual(self.request(ROOT, second, token), (200, canceled))
        self.assertEqual(self.request(target + '/acknowledge', {}, token)[0], 409)
        self.assertEqual(self.state.path.read_bytes(), before)

    def test_device_rebind_hides_prompt_and_prevents_acknowledgment(self):
        _, owner = self.setup_owner()
        token, body = owner['token'], self.intent()
        self.assertEqual(self.request(ROOT, body, token)[0], 200)
        with self.state.transaction():
            self.state.value['ownerWorkspace']['configuration']['devices'][0]['revision'] += 1
            self.state.save()
        status, listed = self.request(ROOT, token=token)
        self.assertEqual(status, 200)
        self.assertEqual(listed['records'][0]['state'], 'invalidated')
        self.assertNotIn('prompt', listed['records'][0])
        with patch('ai_review_queue.now_ms', return_value=NOW + 1000):
            self.assertEqual(self.request(ROOT + '/review-1/acknowledge', {}, token)[0], 409)
        self.assertEqual(self.request(ROOT, body, token)[0], 409)
        self.assertEqual(self.request(ROOT + '/review-1/cancel', {}, token)[0], 200)

    def raw(self, method, path, token=None, body=None, headers=None):
        import http.client
        connection = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=4)
        actual = {'Authorization': 'Bearer ' + token} if token else {}
        actual.update(headers or {})
        try:
            connection.request(method, path, body=body, headers=actual)
            response = connection.getresponse()
            return response.status, response.read(), dict(response.getheaders())
        finally:
            connection.close()

    def raw_socket(self, request):
        import http.client
        import socket
        with socket.create_connection(('127.0.0.1', self.server.server_port), timeout=4) as sock:
            sock.sendall(request)
            sock.shutdown(socket.SHUT_WR)
            with http.client.HTTPResponse(sock) as response:
                response.begin()
                return response.status, response.read(), dict(response.getheaders())

    def test_post_requires_one_ascii_decimal_length_before_body_read(self):
        import json
        from api import ApiHandler
        _, owner = self.setup_owner()
        body = json.dumps(self.intent()).encode()
        size = str(len(body))
        framing = [
            f'Content-Length: +{size}\r\n',
            f'Content-Length: {size[0]}_{size[1:]}\r\n',
            f'Content-Length: -{size}\r\n',
            f'Content-Length: {size} \r\n',
            'Content-Length: \r\n',
            '',
            f'Content-Length: {size}\r\nContent-Length: {size}\r\n',
            f'Content-Length: {size}, {size}\r\n',
            f'Content-Length: {size}\r\nTransfer-Encoding: chunked\r\n',
            f'Content-Length: {size}\r\nTransfer-Encoding: \r\n',
        ]
        before = self.state.path.read_bytes()
        real_read = ApiHandler.read_json
        for headers in framing:
            with self.subTest(framing=headers), patch.object(ApiHandler, 'read_json',
                    autospec=True, side_effect=real_read) as read:
                request = (f'POST {ROOT} HTTP/1.0\r\nAuthorization: Bearer {owner["token"]}\r\n'
                           f'Content-Type: application/json\r\n{headers}\r\n').encode() + body
                status, response, _ = self.raw_socket(request)
                self.assertEqual(status, 400)
                self.assertEqual(json.loads(response)['error']['code'], 'invalid_input')
                read.assert_not_called()
                self.assertEqual(self.state.path.read_bytes(), before)
        self.assertNotIn('aiReviewQueue', ApiState(self.state.path).value)

    def test_raw_target_cannot_be_normalized_into_queue_endpoint(self):
        import contextlib
        import io
        import json
        _, owner = self.setup_owner()
        before = self.state.path.read_bytes()
        logs = io.StringIO()
        marker = 'PRIVATE-REVIEW-RAW-TARGET-MARKER'
        with contextlib.redirect_stdout(logs), contextlib.redirect_stderr(logs):
            for target in ('/' + ROOT, '//' + ROOT, '/' + ROOT + '?' + marker):
                with self.subTest(target=target):
                    status, response, _ = self.raw_socket((
                        f'GET {target} HTTP/1.0\r\nAuthorization: Bearer {owner["token"]}\r\n\r\n').encode())
                    self.assertEqual(status, 400)
                    self.assertEqual(json.loads(response)['error']['code'], 'invalid_input')
                    self.assertNotIn(marker.encode(), response)
        self.assertNotIn(marker, logs.getvalue())
        self.assertEqual(self.state.path.read_bytes(), before)
        self.assertEqual(self.request(ROOT, token=owner['token'])[0], 200)
        self.assertEqual(self.raw_socket(b'GET //v1/health HTTP/1.0\r\n\r\n')[0], 200)

    def test_raw_unsupported_methods_use_private_owner_guard(self):
        import contextlib
        import io
        import json
        _, owner = self.setup_owner()
        legacy = self.state.pair(self.state.issue_pair_code())
        before = self.state.path.read_bytes()
        marker = 'PRIVATE-REVIEW-UNSUPPORTED-MARKER'
        logs = io.StringIO()
        cases = [
            (ROOT, None, 401),
            (ROOT + '?' + marker, None, 401),
            (ROOT, legacy['token'], 403),
            (ROOT, owner['token'], 405),
            (ROOT + '/review-1/cancel', owner['token'], 405),
            (ROOT + '/unknown', owner['token'], 404),
            (ROOT + '?' + marker, owner['token'], 400),
            ('/' + ROOT, owner['token'], 400),
            ('/v1/ai-review-%71ueue', owner['token'], 400),
        ]
        with contextlib.redirect_stdout(logs), contextlib.redirect_stderr(logs):
            for method in ('TRACE', 'UNRECOGNIZED'):
                for target, token, expected in cases:
                    with self.subTest(method=method, target=target, expected=expected):
                        auth = f'Authorization: Bearer {token}\r\n' if token else ''
                        status, response, headers = self.raw_socket(
                            f'{method} {target} HTTP/1.0\r\n{auth}\r\n'.encode())
                        self.assertEqual(status, expected)
                        self.assertTrue(headers['Content-Type'].startswith('application/json'))
                        self.assertIn('error', json.loads(response))
                        self.assertNotIn(marker.encode(), response)
                self.assertEqual(self.raw_socket(
                    f'{method} /v1/health HTTP/1.0\r\n\r\n'.encode())[0], 501)
        self.assertNotIn(marker, logs.getvalue())
        self.assertEqual(self.state.path.read_bytes(), before)
        self.assertEqual(self.request('/v1/health'), (200, {'apiVersion': 1}))

    def test_early_parser_errors_do_not_expose_private_request_target(self):
        import contextlib
        import io
        import socket
        marker = 'PRIVATE-QUEUE-REVIEW-PARSER-SENTINEL'
        before = self.state.path.read_bytes()
        overlong = f'GET {ROOT}/{marker}'.encode().ljust(65537, b'x')
        cases = [
            (f'GET {ROOT}?{marker} extra HTTP/1.0\r\n\r\n'.encode(), 400),
            (f'GET {ROOT}/{marker} extra HTTP/1.0\r\n\r\n'.encode(), 400),
            (f'GET //v1/ai-review-queue?{marker} extra HTTP/1.0\r\n\r\n'.encode(), 400),
            (f'GET /v1/ai-review-%71ueue?{marker} extra HTTP/1.0\r\n\r\n'.encode(), 400),
            (f'GET {ROOT}?{marker} HTTP/{marker}\r\n\r\n'.encode(), 400),
            (overlong, 414),
        ]
        for index, (request, status) in enumerate(cases):
            with self.subTest(case=index):
                logs = io.StringIO()
                with contextlib.redirect_stdout(logs), contextlib.redirect_stderr(logs):
                    with socket.create_connection(('127.0.0.1', self.server.server_port), timeout=4) as sock:
                        sock.sendall(request)
                        sock.shutdown(socket.SHUT_WR)
                        with sock.makefile('rb') as stream:
                            response = stream.read()
                self.assertIn(f'Error code: {status}'.encode(), response)
                if index == 0:
                    self.assertTrue(response.startswith(b'HTTP/1.0 400 '))
                for channel, output in [('response', response), ('logs', logs.getvalue().encode())]:
                    with self.subTest(channel=channel):
                        self.assertNotIn(marker.encode(), output)
        self.assertEqual(self.state.path.read_bytes(), before)
        self.assertEqual(self.request('/v1/health'), (200, {'apiVersion': 1}))

    def test_nonprivate_early_parser_errors_retain_diagnostics(self):
        import contextlib
        import io
        logs = io.StringIO()
        with contextlib.redirect_stdout(logs), contextlib.redirect_stderr(logs):
            status, response, _ = self.raw_socket(b'GET /v1/health extra HTTP/1.0\r\n\r\n')
        self.assertEqual(status, 400)
        self.assertIn(b'Bad request syntax', response)
        self.assertIn(b'/v1/health', response)
        self.assertIn('Bad request syntax', logs.getvalue())
        self.assertIn('/v1/health', logs.getvalue())

    def test_raw_431_parser_errors_do_not_log_private_query(self):
        import contextlib
        import io
        marker = 'PRIVATE-REVIEW-PARSER-MARKER'
        logs = io.StringIO()
        before = self.state.path.read_bytes()
        with contextlib.redirect_stdout(logs), contextlib.redirect_stderr(logs):
            for headers in (b'X-Fixture: value\r\n' * 101, b'X-Fixture: ' + b'x' * 65537 + b'\r\n'):
                status, response, _ = self.raw_socket(
                    f'GET {ROOT}?{marker} HTTP/1.0\r\n'.encode() + headers + b'\r\n')
                self.assertEqual(status, 431)
                self.assertNotIn(marker.encode(), response)
        self.assertNotIn(marker, logs.getvalue())
        self.assertEqual(self.state.path.read_bytes(), before)
        self.assertEqual(self.request('/v1/health'), (200, {'apiVersion': 1}))

    def test_pre_dispatch_timeout_does_not_log_private_query(self):
        import contextlib
        import io
        from api import ApiError, ApiHandler
        _, owner = self.setup_owner()
        marker = 'PRIVATE-REVIEW-TIMEOUT-MARKER'
        logs = io.StringIO()
        with contextlib.redirect_stdout(logs), contextlib.redirect_stderr(logs), \
                patch.object(ApiHandler, 'finish_receiving', side_effect=ApiError(408, 'request_timeout', 'Request timed out.')):
            self.assertEqual(self.raw('GET', ROOT + '?' + marker, owner['token'])[0], 408)
        self.assertNotIn(marker, logs.getvalue())

    def test_targets_methods_and_bodies_are_strict_and_logs_are_private(self):
        import contextlib
        import io
        _, owner = self.setup_owner()
        token = owner['token']
        before = self.state.path.read_bytes()
        marker = 'PRIVATE-PROMPT-MARKER'
        logs = io.StringIO()
        with contextlib.redirect_stdout(logs), contextlib.redirect_stderr(logs):
            for path in [ROOT + '?' + marker, ROOT + '#' + marker,
                         '/v1/ai-review-%71ueue', ROOT + '/%72eview-1/cancel']:
                self.assertEqual(self.raw('GET', path, token)[0], 400)
            for method in ('HEAD', 'PUT', 'PATCH', 'DELETE', 'OPTIONS'):
                self.assertEqual(self.raw(method, ROOT, token)[0], 405)
                self.assertEqual(self.raw(method, ROOT + '?' + marker, token)[0], 400)
            for path, method, body, status in [
                (ROOT + '/unknown', 'GET', None, 404),
                (ROOT + '/review-1/cancel', 'GET', None, 405),
                (ROOT, 'GET', '{}', 400),
                (ROOT + '/review-1/cancel', 'POST', '{"extra":true}', 400),
                (ROOT + '/review-1/acknowledge', 'POST', '[]', 400),
                (ROOT, 'POST', '{}', 400),
                (ROOT, 'POST', '{"prompt":"' + marker + '"}', 400),
                (ROOT, 'POST', '{"prompt":', 400),
            ]:
                self.assertEqual(self.raw(method, path, token, body,
                    {'Content-Type': 'application/json'})[0], status)
            self.assertEqual(self.raw('POST', ROOT, token, '{}')[0], 415)
            self.assertEqual(self.raw('POST', ROOT, token, 'x' * 65537,
                {'Content-Type': 'application/json'})[0], 413)
            self.assertEqual(self.raw('GET', ROOT, token, headers={'Transfer-Encoding': 'chunked'})[0], 400)
        self.assertNotIn(marker, logs.getvalue())
        self.assertEqual(self.state.path.read_bytes(), before)

    def test_authentication_expiry_revocation_and_reset_never_deliver_old_entries(self):
        import secrets
        import time
        from owner_accounts import reset_owner_password
        self.assertEqual(self.request(ROOT)[0], 401)
        legacy = self.state.pair(self.state.issue_pair_code())
        self.assertEqual(self.request(ROOT, token=legacy['token'])[0], 403)
        _, owner = self.setup_owner()
        token = owner['token']
        self.assertEqual(self.request(ROOT, self.intent(), token)[0], 200)
        with self.state.transaction():
            self.state.value['ownerSessions'][owner['tokenId']]['expiresAt'] = time.time() - 1
            self.state.save()
        before = self.state.path.read_bytes()
        for path, body in [(ROOT, None), (ROOT, self.intent()),
                           (ROOT + '/review-1/cancel', {}), (ROOT + '/review-1/acknowledge', {})]:
            status, response = self.request(path, body, token)
            self.assertEqual(status, 401)
            self.assertEqual(response['error']['code'], 'session_expired')
        self.assertEqual(self.state.path.read_bytes(), before)
        password = secrets.token_urlsafe(24)
        reset_owner_password(self.state, password)
        self.assertEqual(self.request(ROOT, token=token)[0], 401)
        status, second = self.request('/v1/account/login',
            {'username': 'HttpOwner', 'password': password, 'deviceName': 'new fixture'})
        self.assertEqual(status, 200)
        self.server.state = ApiState(self.state.path)
        token = second['token']
        self.assertEqual(self.request(ROOT, token=token)[1]['records'], [])
        self.assertEqual(self.request(ROOT, self.intent(), token)[0], 409)
        self.assertEqual(self.request(ROOT + '/review-1/cancel', {}, token)[0], 404)
        self.assertEqual(self.request(ROOT + '/review-1/acknowledge', {}, token)[0], 404)
        self.assertEqual(self.request(ROOT, self.intent(id='fresh'), token)[0], 200)
        self.assertEqual(self.request('/v1/account/revoke', {'sessionId': second['tokenId']}, token)[0], 200)
        self.assertEqual(self.request(ROOT, token=token)[0], 401)

    def test_delete_and_recreate_same_device_revision_cannot_reactivate_intent(self):
        import copy
        _, owner = self.setup_owner()
        token = owner['token']
        self.assertEqual(self.request(ROOT, self.intent(), token)[0], 200)
        workspace = self.request('/v1/account', token=token)[1]['workspace']
        config = copy.deepcopy(workspace['configuration'])
        self.assertEqual(self.request('/v1/account/workspace', {
            'expectedRevision': workspace['revision'],
            'configuration': {'schemaVersion': 1, 'devices': [], 'connections': []}}, token)[0], 200)
        # No queue read during deletion: a poll-only invalidator is unsafe.
        self.assertEqual(self.request('/v1/account/workspace', {
            'expectedRevision': workspace['revision'] + 1, 'configuration': config}, token)[0], 200)
        self.server.state = ApiState(self.state.path)
        with patch('ai_review_queue.now_ms', return_value=NOW + 1000):
            status, listed = self.request(ROOT, token=token)
            self.assertEqual(status, 200)
            self.assertEqual(listed['records'][0]['state'], 'invalidated')
            self.assertNotIn('prompt', listed['records'][0])
            self.assertEqual(self.request(ROOT + '/review-1/acknowledge', {}, token)[0], 409)


    def test_concurrent_create_and_terminal_race_remain_single_durable_record(self):
        from concurrent.futures import ThreadPoolExecutor
        _, owner = self.setup_owner()
        token, body = owner['token'], self.intent(dueAt=NOW)
        with ThreadPoolExecutor(max_workers=4) as pool:
            responses = list(pool.map(lambda _: self.request(ROOT, body, token), range(4)))
        self.assertTrue(all(response == responses[0] for response in responses))
        self.assertEqual(responses[0][0], 200)
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(lambda action: self.request(ROOT + '/review-1/' + action, {}, token),
                                      ('cancel', 'acknowledge')))
        self.assertEqual(sorted(response[0] for response in responses), [200, 409])
        fresh = ApiState(self.state.path)
        self.assertEqual(len(fresh.value['aiReviewQueue']['records']), 1)
        self.server.state = fresh
        row = self.request(ROOT, token=token)[1]['records'][0]
        winner = next(response[1]['record'] for response in responses if response[0] == 200)
        self.assertEqual(row, winner)

    def test_queue_never_executes_or_enters_global_notifications(self):
        import copy
        _, owner = self.setup_owner()
        token = owner['token']
        before = copy.deepcopy(self.state.value)
        with patch.object(self.server.adapter, 'execute') as execute, \
                patch.object(self.server.notifications, 'add') as add, \
                patch.object(self.server.notifications, 'publish') as publish:
            self.assertEqual(self.request(ROOT, self.intent(dueAt=NOW), token)[0], 200)
            self.assertEqual(self.request(ROOT, token=token)[1]['records'][0]['state'], 'due')
            self.assertEqual(self.request(ROOT + '/review-1/acknowledge', {}, token)[0], 200)
            execute.assert_not_called()
            add.assert_not_called()
            publish.assert_not_called()
        persisted = ApiState(self.state.path).value
        persisted.pop('aiReviewQueue')
        self.assertEqual(persisted, before)

    def test_initial_create_rejects_workspace_replaced_during_body_read(self):
        import copy
        import threading
        from api import ApiHandler
        _, owner = self.setup_owner()
        token = owner['token']
        workspace = self.request('/v1/account', token=token)[1]['workspace']
        body = self.intent(workspaceRevision=workspace['revision'], dueAt=NOW)
        entered, release = threading.Event(), threading.Event()
        real_read = ApiHandler.read_json

        def paused(handler, limit=16384):
            payload = real_read(handler, limit)
            if handler.path == ROOT:
                entered.set()
                if not release.wait(3):
                    raise RuntimeError('fixture timeout')
            return payload

        responses = []
        worker = threading.Thread(target=lambda: responses.append(self.request(ROOT, body, token)))
        with patch.object(ApiHandler, 'read_json', paused):
            worker.start()
            try:
                self.assertTrue(entered.wait(2))
                self.assertEqual(self.request('/v1/account/workspace', {
                    'expectedRevision': workspace['revision'],
                    'configuration': {'schemaVersion': 1, 'devices': [], 'connections': []}}, token)[0], 200)
                status, replacement = self.request('/v1/account/workspace', {
                    'expectedRevision': workspace['revision'] + 1,
                    'configuration': workspace['configuration']}, token)
                self.assertEqual(status, 200)
                current = replacement
                self.assertEqual(current['configuration']['devices'][0]['revision'], body['deviceRevision'])
                before, memory = self.state.path.read_bytes(), copy.deepcopy(self.state.value)
            finally:
                release.set()
                worker.join(4)
        self.assertFalse(worker.is_alive())
        self.assertEqual(responses[0][0], 409)
        self.assertEqual(responses[0][1]['error']['code'], 'device_changed')
        self.assertEqual(self.state.path.read_bytes(), before)
        self.assertEqual(self.state.value, memory)
        self.server.state = ApiState(self.state.path)
        self.assertNotIn('aiReviewQueue', self.server.state.value)
        self.assertEqual(self.request(ROOT, token=token)[1]['records'], [])
        refreshed = {**body, 'workspaceRevision': current['revision']}
        status, created = self.request(ROOT, refreshed, token)
        self.assertEqual(status, 200)
        self.assertEqual(created['record'], {**refreshed, 'state': 'due'})

    def test_reauthorize_after_body_read_without_holding_device_lock(self):
        import threading
        from api import ApiHandler
        _, owner = self.setup_owner()
        entered, release = threading.Event(), threading.Event()
        real_read = ApiHandler.read_json
        def paused(handler, limit=16384):
            body = real_read(handler, limit)
            if handler.path == ROOT:
                entered.set()
                if not release.wait(3): raise RuntimeError('fixture timeout')
            return body
        responses = []
        worker = threading.Thread(target=lambda: responses.append(self.request(ROOT, self.intent(), owner['token'])))
        with patch.object(ApiHandler, 'read_json', paused):
            worker.start()
            try:
                self.assertTrue(entered.wait(2))
                self.assertEqual(self.request('/v1/devices', token=owner['token'])[0], 200)
                self.assertEqual(self.request('/v1/account/revoke', {'sessionId': owner['tokenId']}, owner['token'])[0], 200)
            finally:
                release.set()
                worker.join(4)
        self.assertFalse(worker.is_alive())
        self.assertEqual(responses[0][0], 401)
        self.assertNotIn('aiReviewQueue', ApiState(self.state.path).value)

    def test_http_atomic_failure_and_malformed_queue_are_sanitized(self):
        import copy
        import contextlib
        import io
        _, owner = self.setup_owner()
        token = owner['token']
        for target, body in [(ROOT, self.intent()), (ROOT + '/review-1/cancel', {})]:
            if target != ROOT:
                self.assertEqual(self.request(ROOT, self.intent(), token)[0], 200)
            before, memory = self.state.path.read_bytes(), copy.deepcopy(self.state.value)
            logs = io.StringIO()
            with patch('api.os.replace', side_effect=OSError('PRIVATE-FAILURE')), contextlib.redirect_stdout(logs):
                status, response = self.request(target, body, token)
            self.assertEqual(status, 503)
            self.assertNotIn('PRIVATE-FAILURE', str(response) + logs.getvalue())
            self.assertEqual(self.state.path.read_bytes(), before)
            self.assertEqual(self.state.value, memory)
        with self.state.transaction():
            self.state.value['aiReviewQueue']['schemaVersion'] = True
            self.state.save()
        before = self.state.path.read_bytes()
        for path, body in [(ROOT, None), (ROOT, self.intent()),
                           (ROOT + '/review-1/cancel', {}), (ROOT + '/review-1/acknowledge', {})]:
            self.assertEqual(self.request(path, body, token)[0], 503)
        self.assertEqual(self.state.path.read_bytes(), before)
