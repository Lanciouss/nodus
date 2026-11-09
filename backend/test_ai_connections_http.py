"""Real HTTP authorization tests using an isolated controller; no live gateways."""
import time
import unittest
from typing import Any
import test_owner_http


class ConnectionHttpTests(unittest.TestCase):
    state: Any
    server: Any
    base: str
    setUp = test_owner_http.OwnerHttpTests.setUp
    tearDown = test_owner_http.OwnerHttpTests.tearDown
    request = test_owner_http.OwnerHttpTests.request
    setup_owner = test_owner_http.OwnerHttpTests.setup_owner

    def test_unconfigured_connections_are_owner_only_and_default_disabled(self):
        self.assertEqual(self.request('/v1/ai-connections')[0], 401)
        legacy = self.state.pair(self.state.issue_pair_code())
        self.assertEqual(self.request('/v1/ai-connections', token=legacy['token'])[0], 403)
        _, owner = self.setup_owner()
        status, body = self.request('/v1/ai-connections', token=owner['token'])
        self.assertEqual(status, 200)
        self.assertEqual(body, {'schemaVersion': 1, 'controllerId': self.state.value['controllerId'], 'enabled': False, 'connections': []})
        self.assertEqual(self.request('/v1/devices', token=owner['token'])[0], 200)


    def configure_gateway(self, probe=None, *, clock=time.monotonic):
        from ai_connection_service import ConnectionService, GatewayConnection
        self.calls = []
        def describe(*args):
            self.calls.append(args)
            return {'connection': 'available', 'capabilities': {'messages': True, 'images': False, 'reply': False, 'approve': False}}
        binding = dict(id='hermes-local', installationId='installation-1', controllerId=self.state.value['controllerId'], deviceId='hub', deviceRevision=1, tool='hermes')
        self.server.ai_connections = ConnectionService([GatewayConnection(binding, 'ws://127.0.0.1:9999/api/ws', lambda: 'fixture-ticket-only', 'instance-1', 'default')], probe=probe or describe, clock=clock)

    def test_owner_can_check_save_and_revoke_future_consent_over_http(self):
        import json
        _, owner = self.setup_owner()
        self.configure_gateway()
        token = owner['token']
        root = '/v1/ai-connections'
        status, listed = self.request(root, token=token)
        self.assertEqual(status, 200)
        self.assertTrue(listed['enabled'])
        item = listed['connections'][0]
        self.assertEqual(item['connection'], 'unchecked')
        self.assertEqual(item['consent'], {'revision': 0, 'messages': False, 'images': False, 'scope': 'future-only'})
        self.assertEqual(self.calls, [])
        consent = {'expectedRevision': 0, 'installationId': 'installation-1', 'messages': True, 'images': False, 'scope': 'future-only'}
        self.assertEqual(self.request(root + '/hermes-local/consent', consent, token)[0], 409)
        status, checked = self.request(root + '/hermes-local/check', {}, token)
        self.assertEqual(status, 200)
        self.assertEqual(checked['connections'][0]['connection'], 'available')
        self.assertEqual(len(self.calls), 1)
        status, changed = self.request(root + '/hermes-local/consent', consent, token)
        self.assertEqual(status, 200)
        self.assertTrue(changed['connections'][0]['consent']['messages'])
        self.assertFalse(changed['connections'][0]['captureActive'])
        self.assertEqual(self.request(root, token=token)[1], changed)
        with self.state.path.open() as handle:
            self.assertTrue(json.load(handle)['aiConnectionConsent']['hermes-local']['messages'])
        self.assertEqual(self.request(root + '/hermes-local/consent', consent, token)[0], 409)
        self.assertEqual(self.request(root + '/hermes-local/consent', {**consent, 'expectedRevision': 1, 'messages': False}, token)[0], 200)
        self.assertFalse(self.request(root, token=token)[1]['connections'][0]['consent']['messages'])

    def test_expired_capability_can_be_rechecked_and_saved_by_same_owner(self):
        from api import ApiState
        _, owner = self.setup_owner()
        now = [100.0]
        self.configure_gateway(clock=lambda: now[0])
        token, root = owner['token'], '/v1/ai-connections'
        target = root + '/hermes-local'
        status, checked = self.request(target + '/check', {}, token)
        self.assertEqual(status, 200)
        self.assertTrue(checked['connections'][0]['capabilities']['messages'])
        consent = {'expectedRevision': 0, 'installationId': 'installation-1',
                   'messages': True, 'images': False, 'scope': 'future-only'}
        now[0] += 31
        before = self.state.path.read_bytes()
        status, denied = self.request(target + '/consent', consent, token)
        self.assertEqual(status, 409)
        self.assertEqual(denied['error']['code'], 'capability_unavailable')
        self.assertNotIn('connections', denied)
        self.assertEqual(self.state.path.read_bytes(), before)
        status, inventory = self.request(root, token=token)
        self.assertEqual(status, 200)
        self.assertEqual(inventory['connections'][0]['connection'], 'stale')
        self.assertFalse(inventory['connections'][0]['capabilities']['messages'])
        self.assertFalse(inventory['connections'][0]['consent']['messages'])
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.request('/v1/account', token=token)[0], 200)
        status, checked = self.request(target + '/check', {}, token)
        self.assertEqual(status, 200)
        self.assertTrue(checked['connections'][0]['capabilities']['messages'])
        status, saved = self.request(target + '/consent', consent, token)
        self.assertEqual(status, 200)
        self.assertEqual(saved['connections'][0]['consent'],
                         {'revision': 1, 'messages': True, 'images': False, 'scope': 'future-only'})
        self.assertEqual(self.request(root, token=token), (200, saved))
        self.assertTrue(ApiState(self.state.path).value['aiConnectionConsent']['hermes-local']['messages'])
        self.assertEqual(len(self.calls), 2)

    def test_delete_recreate_never_resurrects_consent_with_or_without_absence_read(self):
        import copy
        from api import ApiState
        from test_owner_accounts import CONFIG
        _, owner = self.setup_owner()
        self.configure_gateway()
        token, root = owner['token'], '/v1/ai-connections'
        target = root + '/hermes-local'
        self.assertEqual(self.request(target + '/check', {}, token)[0], 200)
        body = {'expectedRevision': 0, 'installationId': 'installation-1',
                'messages': True, 'images': False, 'scope': 'future-only'}
        status, enabled = self.request(target + '/consent', body, token)
        self.assertEqual(status, 200)
        workspace_revision = 1
        for observe_absence, different_host in ((False, False), (True, False),
                                               (False, True), (True, True)):
            with self.subTest(observe_absence=observe_absence, different_host=different_host):
                old_revision = enabled['connections'][0]['consent']['revision']
                status, removed = self.request('/v1/account/workspace', {
                    'expectedRevision': workspace_revision,
                    'configuration': {'schemaVersion': 1, 'devices': [], 'connections': []},
                }, token)
                self.assertEqual(status, 200)
                if observe_absence:
                    self.assertEqual(self.request(root, token=token), (200, {
                        'schemaVersion': 1, 'controllerId': self.state.value['controllerId'],
                        'enabled': True, 'connections': [],
                    }))
                replacement = copy.deepcopy(CONFIG)
                if different_host:
                    replacement['devices'][0].update(name='Replacement device', host='replacement.example')
                status, recreated = self.request('/v1/account/workspace', {
                    'expectedRevision': removed['revision'], 'configuration': replacement,
                }, token)
                self.assertEqual(status, 200)
                workspace_revision = recreated['revision']
                self.assertEqual(recreated['configuration']['devices'][0]['revision'], 1)
                self.state = self.server.state = ApiState(self.state.path)
                status, inventory = self.request(root, token=token)
                self.assertEqual(status, 200)
                current = inventory['connections'][0]['consent']
                self.assertEqual(current, {'revision': old_revision + 1, 'messages': False,
                                           'images': False, 'scope': 'future-only'})
                self.state = self.server.state = ApiState(self.state.path)
                self.assertEqual(self.request(root, token=token), (200, inventory))
                before = self.state.path.read_bytes()
                status, denied = self.request(target + '/consent', {
                    **body, 'expectedRevision': old_revision,
                }, token)
                self.assertEqual(status, 409)
                self.assertEqual(denied['error']['code'], 'consent_conflict')
                self.assertEqual(self.state.path.read_bytes(), before)
                status, enabled = self.request(target + '/consent', {
                    **body, 'expectedRevision': current['revision'],
                }, token)
                self.assertEqual(status, 200)
                self.assertTrue(enabled['connections'][0]['consent']['messages'])

    def register_connections(self, bindings):
        from ai_connection_service import ConnectionService, GatewayConnection
        self.server.ai_connections = ConnectionService([
            GatewayConnection(binding, 'ws://127.0.0.1:9999/api/ws',
                              lambda: 'fixture-ticket-only', 'instance-1', 'default')
            for binding in bindings
        ], probe=lambda *_: {'connection': 'available', 'capabilities': {'messages': True}})

    def test_rejected_consent_posts_never_write_uninitialized_or_rebound_projections(self):
        import copy
        from api import ApiState
        from unittest.mock import patch
        _, owner = self.setup_owner()
        token, root = owner['token'], '/v1/ai-connections'
        original = copy.deepcopy(self.state.value)
        for count in (1, 3):
            for rebound in (False, True):
                for reject in ('malformed', 'capability', 'cas', 'installation', 'binding'):
                    with self.subTest(count=count, rebound=rebound, reject=reject):
                        with self.state.transaction():
                            self.state.value = copy.deepcopy(original)
                            self.state.save()
                        bindings: list[dict[str, Any]] = [dict(id=f'connection-{index}', installationId=f'install-{index}',
                                         controllerId=self.state.value['controllerId'], deviceId='hub',
                                         deviceRevision=1, tool='hermes') for index in range(count)]
                        self.register_connections(bindings)
                        if rebound:
                            for binding in bindings:
                                path = root + '/' + binding['id']
                                self.assertEqual(self.request(path + '/check', {}, token)[0], 200)
                                self.assertEqual(self.request(path + '/consent', {
                                    'expectedRevision': 0, 'installationId': binding['installationId'],
                                    'messages': True, 'images': False, 'scope': 'future-only',
                                }, token)[0], 200)
                            bindings = [{**binding, 'installationId': binding['installationId'] + '-new'}
                                        for binding in bindings]
                        if reject == 'binding':
                            bindings[-1] = {**bindings[-1], 'deviceId': 'missing'}
                        self.register_connections(bindings)
                        selected = bindings[-1]
                        body = {'expectedRevision': 2 if rebound else 0,
                                'installationId': selected['installationId'], 'messages': False,
                                'images': False, 'scope': 'future-only'}
                        if reject == 'malformed':
                            body = {}
                        elif reject == 'capability':
                            body['messages'] = True  # Fresh registry has no checked capability.
                        elif reject == 'cas':
                            body['expectedRevision'] = 999
                        elif reject == 'installation':
                            body['installationId'] = 'other-installation'
                        codes = {'malformed': 'invalid_input', 'capability': 'capability_unavailable',
                                 'cas': 'consent_conflict', 'installation': 'connection_changed',
                                 'binding': 'connection_changed'}
                        before = self.state.path.read_bytes()
                        memory = copy.deepcopy(self.state.value)
                        with patch.object(self.state, 'save', wraps=self.state.save) as save:
                            status, denied = self.request(root + '/' + selected['id'] + '/consent', body, token)
                            self.assertEqual(status, 400 if reject == 'malformed' else 409)
                            self.assertEqual(denied['error']['code'], codes[reject])
                            self.assertNotIn('connections', denied)
                            save.assert_not_called()
                        self.assertEqual(self.state.path.read_bytes(), before)
                        self.assertEqual(self.state.value, memory)
                        self.assertEqual(ApiState(self.state.path).value, memory)

    def test_workspace_appearance_edit_invalidates_unsubmitted_consent_draft(self):
        import copy
        from test_owner_accounts import PRESENTATION
        _, owner = self.setup_owner()
        self.configure_gateway()
        token, root = owner['token'], '/v1/ai-connections'
        target = root + '/hermes-local'
        self.assertEqual(self.request(target + '/check', {}, token)[0], 200)
        self.assertEqual(self.request('/v1/account/workspace', {
            'expectedRevision': 1, 'presentation': PRESENTATION,
        }, token)[0], 200)
        before = self.state.path.read_bytes()
        memory = copy.deepcopy(self.state.value)
        status, denied = self.request(target + '/consent', {
            'expectedRevision': 0, 'installationId': 'installation-1',
            'messages': True, 'images': False, 'scope': 'future-only',
        }, token)
        self.assertEqual(status, 409)
        self.assertEqual(denied['error']['code'], 'consent_conflict')
        self.assertEqual(self.state.path.read_bytes(), before)
        self.assertEqual(self.state.value, memory)
        status, inventory = self.request(root, token=token)
        self.assertEqual(status, 200)
        self.assertEqual(inventory['connections'][0]['consent'], {
            'revision': 1, 'messages': False, 'images': False, 'scope': 'future-only',
        })

    def test_consent_and_mixed_projections_commit_once_or_roll_back_on_atomic_replace_failure(self):
        import copy
        import json
        from api import ApiState
        from pathlib import Path
        from unittest.mock import patch
        _, owner = self.setup_owner()
        token, root = owner['token'], '/v1/ai-connections'
        bindings: list[dict[str, Any]] = [dict(
            id=identifier, installationId='install-' + identifier,
            controllerId=self.state.value['controllerId'], deviceId='hub',
            deviceRevision=1, tool='hermes') for identifier in ('rebound', 'selected')]
        self.register_connections(bindings)
        for binding in bindings:
            path = root + '/' + binding['id']
            self.assertEqual(self.request(path + '/check', {}, token)[0], 200)
            self.assertEqual(self.request(path + '/consent', {
                'expectedRevision': 0, 'installationId': binding['installationId'],
                'messages': True, 'images': False, 'scope': 'future-only',
            }, token)[0], 200)
        # One fresh baseline, one rebound invalidation, and one accepted revoke.
        self.register_connections([
            {**bindings[0], 'id': 'new'},
            {**bindings[0], 'installationId': 'replacement'}, bindings[1],
        ])
        body = {'expectedRevision': 1, 'installationId': 'install-selected',
                'messages': False, 'images': False, 'scope': 'future-only'}
        before = self.state.path.read_bytes()
        memory = copy.deepcopy(self.state.value)
        from os import replace
        def fail_selected_commit(source, destination):
            pending = json.loads(Path(source).read_text())['aiConnectionConsent']
            if not pending['selected']['messages']:
                raise OSError('private fixture atomic-replace failure')
            return replace(source, destination)
        with patch('api.os.replace', side_effect=fail_selected_commit) as atomic_replace:
            status, denied = self.request(root + '/selected/consent', body, token)
            self.assertEqual(status, 503)
            self.assertEqual(denied['error']['code'], 'consent_unavailable')
            self.assertNotIn('private', json.dumps(denied))
            self.assertNotIn('connections', denied)
            self.assertEqual(self.state.path.read_bytes(), before)
            self.assertEqual(self.state.value, memory)
            atomic_replace.assert_called_once()
        self.assertEqual(ApiState(self.state.path).value, memory)
        self.assertEqual(list(self.state.path.parent.glob('.state-*')), [])
        self.state = self.server.state = ApiState(self.state.path)
        with patch.object(self.state, 'save', wraps=self.state.save) as save:
            status, saved = self.request(root + '/selected/consent', body, token)
            self.assertEqual(status, 200)
            save.assert_called_once()
        expected = {'new': 0, 'rebound': 2, 'selected': 2}
        self.assertEqual({row['id']: row['consent']['revision'] for row in saved['connections']}, expected)
        self.assertTrue(all(not row['consent']['messages'] for row in saved['connections']))
        self.assertTrue(all(not row['captureActive'] for row in saved['connections']))
        self.state = self.server.state = ApiState(self.state.path)
        with patch.object(self.state, 'save', wraps=self.state.save) as save:
            self.assertEqual(self.request(root, token=token), (200, saved))
            save.assert_not_called()
        stored = self.state.value['aiConnectionConsent']
        self.assertEqual({key: row['revision'] for key, row in stored.items()}, expected)
        self.assertTrue(all(not row['messages'] for row in stored.values()))

    def test_late_projection_limit_rejection_does_not_save_any_entries(self):
        import copy
        from api import ApiState
        from ai_connection_policy import public_connection
        from unittest.mock import patch
        _, owner = self.setup_owner()
        binding = dict(id='selected', installationId='installation-1',
                       controllerId=self.state.value['controllerId'], deviceId='hub',
                       deviceRevision=1, tool='hermes')
        with self.state.transaction():
            for index in range(31):
                public_connection(self.state, {**binding, 'id': f'connection-{index}'}, {})
        selected = {**binding, 'id': 'connection-0'}
        self.register_connections([selected, {**binding, 'id': 'new-one'}, {**binding, 'id': 'new-two'}])
        before = self.state.path.read_bytes()
        memory = copy.deepcopy(self.state.value)
        with patch.object(self.state, 'save', wraps=self.state.save) as save:
            status, denied = self.request('/v1/ai-connections/connection-0/consent', {
                'expectedRevision': 0, 'installationId': 'installation-1',
                'messages': False, 'images': False, 'scope': 'future-only',
            }, owner['token'])
            self.assertEqual(status, 409)
            self.assertEqual(denied['error']['code'], 'consent_limit')
            save.assert_not_called()
        self.assertEqual(self.state.path.read_bytes(), before)
        self.assertEqual(self.state.value, memory)
        self.assertEqual(ApiState(self.state.path).value, memory)

    def assert_independent_revocation(self, removed):
        import copy
        from api import ApiState
        from ai_connection_service import ConnectionService, GatewayConnection
        _, owner = self.setup_owner()
        token, root = owner['token'], '/v1/ai-connections'
        with self.state.transaction():
            devices = self.state.value['ownerWorkspace']['configuration']['devices']
            devices.append({**copy.deepcopy(devices[0]), 'id': 'second-device'})
            self.state.save()
        calls = []
        def probe(*args):
            calls.append(args)
            return {'connection': 'available', 'capabilities': {'messages': True}}
        # A stale entry preceding the valid target must not block revocation.
        registrations = [GatewayConnection(
            dict(id=identifier, installationId='install-' + identifier,
                 controllerId=self.state.value['controllerId'], deviceId=device,
                 deviceRevision=1, tool='hermes'),
            'ws://127.0.0.1:9999/api/ws', lambda: 'fixture-ticket-only',
            'instance-1', 'default')
            for identifier, device in [('connection-b', 'second-device'), ('connection-a', 'hub')]]
        self.server.ai_connections = ConnectionService(registrations, probe=probe)
        def consent(identifier, revision=0, messages=True):
            return {'expectedRevision': revision, 'installationId': 'install-' + identifier,
                    'messages': messages, 'images': False, 'scope': 'future-only'}
        for identifier in ('connection-a', 'connection-b'):
            self.assertEqual(self.request(root + '/' + identifier + '/check', {}, token)[0], 200)
            self.assertEqual(self.request(root + '/' + identifier + '/consent', consent(identifier), token)[0], 200)
        with self.state.transaction():
            devices = self.state.value['ownerWorkspace']['configuration']['devices']
            if removed:
                devices.pop()
            else:
                devices[-1]['revision'] += 1
            self.state.save()
        with self.subTest(operation='inventory'):
            status, inventory = self.request(root, token=token)
            self.assertEqual(status, 200)
            self.assertEqual([item['id'] for item in inventory['connections']], ['connection-a'])
            self.assertTrue(inventory['connections'][0]['consent']['messages'])
        status, revoked = self.request(root + '/connection-a/consent', consent('connection-a', 1, False), token)
        self.assertEqual(status, 200)
        self.assertEqual([item['id'] for item in revoked['connections']], ['connection-a'])
        self.assertEqual(revoked['connections'][0]['consent'],
                         {'revision': 2, 'messages': False, 'images': False, 'scope': 'future-only'})
        self.assertEqual(self.request(root, token=token), (200, revoked))
        stored = ApiState(self.state.path).value['aiConnectionConsent']
        self.assertFalse(stored['connection-a']['messages'])
        self.assertTrue(stored['connection-b']['messages'])  # Tombstone is not projected.
        before = self.state.path.read_bytes()
        for action, body in [('check', {}), ('consent', consent('connection-b', 1, False))]:
            status, denied = self.request(root + '/connection-b/' + action, body, token)
            self.assertEqual(status, 409)
            self.assertNotIn('connections', denied)
        self.assertEqual(len(calls), 2)  # Stale target is denied before any probe.
        self.assertEqual(self.state.path.read_bytes(), before)

    def test_removed_unrelated_device_does_not_block_inventory_or_revocation(self):
        self.assert_independent_revocation(removed=True)

    def test_revised_unrelated_device_does_not_block_inventory_or_revocation(self):
        self.assert_independent_revocation(removed=False)

    def test_inventory_does_not_hide_non_binding_policy_errors(self):
        from unittest.mock import patch
        from owner_accounts import AccountError
        _, owner = self.setup_owner()
        self.configure_gateway()
        for status, code in [(400, 'invalid_connection'), (403, 'owner_required'),
                             (409, 'consent_limit'), (503, 'consent_unavailable')]:
            with self.subTest(code=code), patch('ai_connections_http.public_connection',
                    side_effect=AccountError(status, code, 'Unavailable.')):
                result, body = self.request('/v1/ai-connections', token=owner['token'])
                self.assertEqual(result, status)
                self.assertNotIn('connections', body)

    def test_probe_reauthorizes_after_io_and_keeps_device_api_unblocked(self):
        import threading
        _, owner = self.setup_owner()
        entered, release = threading.Event(), threading.Event()
        def probe(*_):
            entered.set()
            if not release.wait(3): raise RuntimeError('fixture timeout')
            return {'connection': 'available', 'capabilities': {'messages': True}}
        self.configure_gateway(probe)
        responses = []
        worker = threading.Thread(target=lambda: responses.append(self.request('/v1/ai-connections/hermes-local/check', {}, owner['token'])))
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
        self.assertNotIn('connections', responses[0][1])

    def test_check_refuses_untrusted_settings_and_foreign_or_rebound_devices(self):
        _, owner = self.setup_owner()
        self.configure_gateway()
        root = '/v1/ai-connections'
        for path, body, status in [('/hermes-local/check', {'endpoint': 'http://private-marker'}, 400),
                                   ('/hermes-local/messages', {}, 404),
                                   ('/hermes-local/submit', {}, 404),
                                   ('/missing/check', {}, 404),
                                   ('/%68ermes-local/check', {}, 400)]:
            self.assertEqual(self.request(root + path, body, owner['token'])[0], status)
        legacy = self.state.pair(self.state.issue_pair_code())
        self.assertEqual(self.request(root + '/hermes-local/check', {}, legacy['token'])[0], 403)
        with self.state.transaction():
            self.state.value['ownerWorkspace']['configuration']['devices'][0]['revision'] += 1
            self.state.save()
        self.assertEqual(self.request(root + '/hermes-local/check', {}, owner['token'])[0], 409)
        self.assertEqual(self.calls, [])

    def test_unknown_query_and_methods_are_rejected_without_echoing_input(self):
        import contextlib
        import http.client
        import io
        _, owner = self.setup_owner()
        logs = io.StringIO()
        with contextlib.redirect_stdout(logs):
            self.assertEqual(self.request('/v1/ai-connections?token=PRIVATE-MARKER', token=owner['token'])[0], 400)
            for method in ('HEAD', 'PUT', 'PATCH', 'DELETE', 'OPTIONS'):
                connection = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=4)
                try:
                    connection.request(method, '/v1/ai-connections', headers={'Authorization': 'Bearer ' + owner['token']})
                    response = connection.getresponse()
                    self.assertEqual(response.status, 405)
                    self.assertEqual(response.getheader('Cache-Control'), 'no-store')
                    response.read()
                finally:
                    connection.close()
        self.assertNotIn('PRIVATE-MARKER', logs.getvalue())


if __name__ == '__main__':
    unittest.main()
