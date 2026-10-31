import copy
import json
import secrets
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from api import ApiServer, ApiState
from test_api import FakeAdapter
from test_owner_accounts import CONFIG, PRESENTATION

class OwnerHttpTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.state = ApiState(Path(self.tmp.name) / 'state.json')
        self.server = ApiServer(('127.0.0.1', 0), FakeAdapter(), self.state)
        self.worker = threading.Thread(target=self.server.serve_forever, daemon=True); self.worker.start()
        self.base = f'http://127.0.0.1:{self.server.server_port}'
    def tearDown(self):
        self.server.shutdown(); self.server.server_close(); self.worker.join(); self.tmp.cleanup()
    def request(self, path, body=None, token=None):
        headers = {'Content-Type': 'application/json'}
        if token: headers['Authorization'] = 'Bearer ' + token
        request = Request(self.base + path, headers=headers, data=json.dumps(body).encode() if body is not None else None)
        try:
            with urlopen(request, timeout=4) as response: return response.status, json.load(response)
        except HTTPError as response:
            with response: return response.code, json.load(response)
    def setup_owner(self):
        return self.request('/v1/account/setup', {'username': 'HttpOwner', 'password': secrets.token_urlsafe(24), 'deviceName': 'HTTP test', 'code': self.state.issue_pair_code(), 'configuration': CONFIG, 'presentation': PRESENTATION})
    def test_owner_routes_require_correct_authorization_and_session_can_use_existing_device_api(self):
        self.assertEqual(self.request('/v1/account/status'), (200, {'configured': False}))
        self.assertEqual(self.request('/v1/account')[0], 401)
        status, session = self.setup_owner(); self.assertEqual(status, 200)
        self.assertEqual(self.request('/v1/account', token=session['token'])[0], 200)
        self.assertEqual(self.request('/v1/devices', token=session['token'])[0], 200)
        self.assertEqual(self.request('/v1/account/workspace', {'expectedRevision': 1, 'presentation': PRESENTATION})[0], 401)
        self.assertEqual(self.request('/v1/account/workspace', {'expectedRevision': 1, 'presentation': PRESENTATION}, session['token'])[0], 200)
        self.assertEqual(self.request('/v1/account/workspace', {'expectedRevision': 1, 'presentation': PRESENTATION}, session['token'])[0], 409)
        self.assertEqual(self.request('/v1/account/revoke', {'sessionId': session['tokenId']}, session['token'])[0], 200)
        self.assertEqual(self.request('/v1/devices', token=session['token'])[0], 401)
    def test_legacy_tokens_cannot_change_account_and_unknown_fields_are_rejected(self):
        _, owner = self.setup_owner()
        legacy = self.state.pair(self.state.issue_pair_code())
        self.assertEqual(self.request('/v1/account', token=legacy['token'])[0], 403)
        self.assertEqual(self.request('/v1/account/revoke', {'sessionId': owner['tokenId']}, legacy['token'])[0], 403)
        self.assertEqual(self.request('/v1/account/workspace', {'expectedRevision': 1, 'password': 'not-a-real-password'}, owner['token'])[0], 400)
        self.assertEqual(self.request('/v1/account/unknown', token=owner['token'])[0], 404)

    def test_account_workspaces_have_a_bounded_larger_body_without_expanding_power_requests(self):
        _, owner = self.setup_owner()
        config = copy.deepcopy(CONFIG)
        for index in range(1, 32):
            device = copy.deepcopy(CONFIG['devices'][0])
            device.update(id=f'hub-{index}', controllerId=f'hub-{index}', name='Controller ' + 'x' * 50, host='x' * 200)
            device['controller']['wakeInstructions'] = 'x' * 300
            config['devices'].append(device)
        body = {'expectedRevision': 1, 'configuration': config}
        self.assertGreater(len(json.dumps(body)), 16384)
        self.assertEqual(self.request('/v1/account/workspace', body, owner['token'])[0], 200)
        self.assertEqual(self.request('/v1/account/login', {'padding': 'x' * 65536})[0], 413)
        self.assertEqual(self.request('/v1/pair', {'padding': 'x' * 16384})[0], 413)

if __name__ == '__main__': unittest.main()
