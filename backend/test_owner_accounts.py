import copy
import hashlib
import json
import secrets
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from api import ApiError, ApiState
from owner_accounts import AccountError, account_request, reset_owner_password, sync_owner_notifications, validate_configuration, retire_owner_sessions

PRESENTATION = {'themeName': 'obsidian', 'contrast': 'low', 'reduceMotion': False, 'fluidBackground': True}
CONFIG = {'schemaVersion': 1, 'devices': [{'id': 'hub', 'revision': 1, 'name': 'Test controller', 'host': '', 'remoteId': 'server', 'controllerId': 'hub', 'controller': {'availability': 'unknown', 'wakeInstructions': '', 'sendsWakePackets': False}, 'wake': {'method': 'rtc'}, 'timezone': 'Asia/Manila'}], 'connections': [{'controllerId': 'hub', 'baseUrl': 'https://controller.example.ts.net:8444'}]}

class OwnerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.state = ApiState(Path(self.tmp.name) / 'state.json')
        self.password = secrets.token_urlsafe(24)
    def tearDown(self):
        self.tmp.cleanup()
    def call(self, path='', body=None, session=None):
        return account_request(self.state, '/v1/account' + path, 'POST' if body is not None else 'GET', body, 'Bearer ' + session['token'] if session else '')
    def setup(self):
        return self.call('/setup', {'username': 'Owner', 'password': self.password, 'deviceName': 'Test browser', 'code': self.state.issue_pair_code(), 'configuration': copy.deepcopy(CONFIG), 'presentation': dict(PRESENTATION)})
    def login(self, password=None):
        return self.call('/login', {'username': 'OWNER', 'password': password or self.password, 'deviceName': 'Second client'})
    def test_setup_requires_fresh_controller_code_and_never_persists_raw_credentials(self):
        self.assertFalse(self.call('/status')['configured'])
        session = self.setup()
        self.assertTrue(self.call('/status')['configured'])
        raw = self.state.path.read_text()
        self.assertNotIn(self.password, raw)
        self.assertNotIn(session['token'], raw)
        self.assertIn('owner', self.call(session=session)['username'])
        self.assertNotIn('salt', json.dumps(self.call(session=session)))
        with self.assertRaises(AccountError): self.setup()
    def test_independent_logins_share_configuration_and_reject_stale_writes(self):
        first, second = self.setup(), self.login()
        self.assertNotEqual(first['token'], second['token'])
        doc = self.call(session=first)['workspace']
        changed = copy.deepcopy(doc['configuration']); changed['devices'][0]['name'] = 'Renamed once'; changed['devices'][0]['revision'] += 1
        saved = self.call('/workspace', {'expectedRevision': doc['revision'], 'configuration': changed}, first)
        self.assertEqual(self.call(session=second)['workspace']['configuration']['devices'][0]['name'], 'Renamed once')
        with self.assertRaisesRegex(AccountError, 'another client'):
            self.call('/workspace', {'expectedRevision': doc['revision'], 'configuration': CONFIG}, second)
        self.assertEqual(self.call(session=second)['workspace']['revision'], saved['revision'])
    def test_configuration_writes_cannot_hide_a_device_change_behind_the_same_revision(self):
        owner = self.setup()
        changed = copy.deepcopy(CONFIG)
        changed['devices'][0]['name'] = 'Changed elsewhere'
        with self.assertRaisesRegex(AccountError, 'device changed'):
            self.call('/workspace', {'expectedRevision': 1, 'configuration': changed}, owner)
        self.assertEqual(self.call(session=owner)['workspace']['revision'], 1)

    def test_invalid_combined_save_leaves_memory_and_disk_unchanged(self):
        owner = self.setup()
        before = self.call(session=owner)['workspace']
        disk = self.state.path.read_bytes()
        changed = copy.deepcopy(CONFIG)
        changed['devices'][0].update(name='Must not persist', revision=2)
        with self.assertRaises(AccountError):
            self.call('/workspace', {'expectedRevision': 1, 'configuration': changed, 'presentation': {**PRESENTATION, 'contrast': 'invalid'}}, owner)
        self.assertEqual(self.call(session=owner)['workspace'], before)
        self.assertEqual(self.state.path.read_bytes(), disk)

    def test_invalid_password_does_not_consume_setup_code(self):
        code = self.state.issue_pair_code()
        with self.assertRaises(AccountError):
            self.call('/setup', {'username': 'Owner', 'password': 'too short', 'deviceName': 'Test', 'code': code, 'configuration': CONFIG, 'presentation': PRESENTATION})
        self.assertIsNotNone(self.state.value['pairCode'])
        session = self.call('/setup', {'username': 'Owner', 'password': self.password, 'deviceName': 'Test', 'code': code, 'configuration': CONFIG, 'presentation': PRESENTATION})
        self.assertEqual(self.call(session=session)['username'], 'owner')

    def test_revoke_is_per_session_and_expired_credentials_cannot_open_api_or_terminal(self):
        first, second = self.setup(), self.login()
        self.call('/revoke', {'sessionId': second['tokenId']}, first)
        with self.assertRaises(ApiError): self.call(session=second)
        self.assertEqual(self.call(session=first)['username'], 'owner')
        with self.state.transaction():
            self.state.value['ownerSessions'][first['tokenId']]['expiresAt'] = time.time() - 1
            self.state.save()
            with self.assertRaises(ApiError): self.state.authenticate('Bearer ' + first['token'])
    def test_wrong_logins_are_rate_limited_before_more_password_work(self):
        self.setup()
        for _ in range(11):
            with self.assertRaises(AccountError): self.login(secrets.token_urlsafe(24))
        with patch('owner_accounts.password_digest') as digest:
            with self.assertRaisesRegex(AccountError, 'five minutes'): self.login()
            digest.assert_not_called()
    def test_legacy_pairing_retains_power_access_but_cannot_read_owner_workspace(self):
        legacy = self.state.pair(self.state.issue_pair_code())
        owner = self.setup()
        with self.state.transaction(): self.assertEqual(self.state.authenticate('Bearer ' + legacy['token']), legacy['tokenId'])
        with self.assertRaisesRegex(AccountError, 'owner account'): self.call(session=legacy)
        self.call('/revoke', {'sessionId': legacy['tokenId']}, owner)
        with self.assertRaises(ApiError): self.call(session=legacy)
    def test_workspace_rejects_credentials_extra_fields_unsafe_urls_and_invalid_relationships(self):
        for edit in [lambda c: c.update(token='not-a-real-token'), lambda c: c['devices'][0].update(password='not-a-real-password'), lambda c: c['connections'][0].update(baseUrl='https://user:password@example.test'), lambda c: c['devices'][0].update(controllerId='missing')]:
            value = copy.deepcopy(CONFIG); edit(value)
            with self.assertRaises(AccountError): validate_configuration(value)
        self.assertEqual(validate_configuration(CONFIG), CONFIG)
    def test_notification_destination_is_shared_only_between_owner_sessions(self):
        legacy = self.state.pair(self.state.issue_pair_code())
        first, second = self.setup(), self.login()
        with self.state.transaction():
            self.state.value['notificationModes'] = {first['tokenId']: 'ntfy', legacy['tokenId']: 'off'}
            self.state.value['notificationDestinations'] = {first['tokenId']: {'server': 'https://ntfy.example.test', 'topic': 'fixture-only'}}
            sync_owner_notifications(self.state, first['tokenId'])
            self.assertEqual(self.state.value['notificationModes'][second['tokenId']], 'ntfy')
            self.assertEqual(self.state.value['notificationModes'][legacy['tokenId']], 'off')
        third = self.login()
        with self.state.transaction(): self.assertEqual(self.state.value['notificationDestinations'][third['tokenId']]['topic'], 'fixture-only')
        self.assertNotIn('notificationDestinations', self.call(session=first))
    def test_retirement_for_rollback_revokes_account_sessions_without_deleting_owner_data(self):
        legacy = self.state.pair(self.state.issue_pair_code())
        owner = self.setup()
        retire_owner_sessions(self.state)
        with self.assertRaises(ApiError): self.call(session=owner)
        with self.state.transaction():
            self.assertEqual(self.state.authenticate('Bearer ' + legacy['token']), legacy['tokenId'])
            self.assertEqual(self.state.value['ownerWorkspace']['configuration'], CONFIG)
        self.assertEqual(self.call(session=self.login())['username'], 'owner')

    def test_root_recovery_revokes_owner_sessions_but_preserves_workspace_and_legacy_pairings(self):
        legacy = self.state.pair(self.state.issue_pair_code())
        first = self.setup()
        password = secrets.token_urlsafe(24)
        reset_owner_password(self.state, password)
        with self.assertRaises(ApiError): self.call(session=first)
        self.assertEqual(self.call(session=self.login(password))['workspace']['configuration'], CONFIG)
        with self.state.transaction(): self.assertEqual(self.state.authenticate('Bearer ' + legacy['token']), legacy['tokenId'])

if __name__ == '__main__': unittest.main()
