"""Consent contract tests; all durable state lives in disposable scratch."""
import copy
import importlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from api import ApiState
from owner_accounts import AccountError, reset_owner_password

DEFAULT = object()


class ConnectionPolicyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='nodus-consent-')
        self.addCleanup(self.tmp.cleanup)
        self.state = ApiState(Path(self.tmp.name) / 'state.json')
        with self.state.transaction():
            self.state.value['owner'] = {
                'username': 'fixture-owner', 'salt': '01' * 16,
                'digest': '02' * 32, 'iterations': 600_000,
            }
            self.state.value['ownerWorkspace'] = {
                'revision': 1,
                'configuration': {'schemaVersion': 1, 'connections': [], 'devices': [
                    {'id': 'hub', 'revision': 1, 'name': 'Fixture', 'host': '',
                     'controllerId': None, 'controller': None,
                     'wake': {'method': 'none'}, 'timezone': 'Asia/Manila'},
                ]},
            }
            self.state.save()
        self.binding = {
            'id': 'hermes-one', 'installationId': 'install-one',
            'controllerId': self.state.value['controllerId'], 'deviceId': 'hub',
            'tool': 'hermes', 'deviceRevision': 1,
        }
        self.capabilities = {'messages': True, 'images': True, 'reply': True, 'approve': True}

    def policy(self):
        try:
            return importlib.import_module('ai_connection_policy')
        except ModuleNotFoundError:
            self.fail('The consent policy module is not implemented.')

    def read(self, binding=None, capabilities=DEFAULT, fresh=False):
        state = ApiState(self.state.path) if fresh else self.state
        with state.transaction():
            return self.policy().public_connection(
                state, self.binding if binding is None else binding,
                self.capabilities if capabilities is DEFAULT else capabilities)

    def update(self, body, binding=None, capabilities=DEFAULT):
        with self.state.transaction():
            return self.policy().update_consent(
                self.state, self.binding if binding is None else binding,
                self.capabilities if capabilities is DEFAULT else capabilities, body)

    def body(self, revision=0, messages=True, images=False, **changes):
        return {'expectedRevision': revision, 'installationId': self.binding['installationId'],
                'messages': messages, 'images': images, 'scope': 'future-only', **changes}

    def rejected(self, operation, status=None):
        with self.state.transaction():
            pass
        before = self.state.path.read_bytes()
        memory = copy.deepcopy(self.state.value)
        with patch.object(self.state, 'save', wraps=self.state.save) as save:
            try:
                operation()
            except AccountError as error:
                self.assertLessEqual(len(str(error)), 120)
                if status is not None:
                    self.assertEqual(error.status, status)
            except Exception as error:
                self.fail(f'Expected bounded AccountError, got {type(error).__name__}.')
            else:
                self.fail('Invalid policy operation was accepted.')
            save.assert_not_called()
        self.assertEqual(self.state.path.read_bytes(), before)
        self.assertEqual(self.state.value, memory)

    def test_request_schema_is_exact_with_strict_booleans_and_safe_revision(self):
        invalid = [self.body(extra='private-value'), None, [], {},
                   self.body(scope='all-history'), self.body(messages=False, images=True)]
        for field in self.body():
            body = self.body()
            del body[field]
            invalid.append(body)
        for field in ('messages', 'images'):
            for value in (0, 1, 'true', None, [], {}):
                invalid.append({**self.body(), field: value})
        for value in (True, False, -1, 2**53, 0.0, '0', None):
            invalid.append(self.body(expectedRevision=value))
        for body in invalid:
            with self.subTest(body=body):
                self.rejected(lambda: self.update(body), 400)

    def test_public_defaults_are_exact_detached_and_never_claim_capture(self):
        result = self.read()
        expected = {key: self.binding[key] for key in
                    ('id', 'installationId', 'controllerId', 'deviceId', 'tool')}
        expected.update(capabilities={'messages': True, 'images': True, 'reply': False, 'approve': False},
                        consent={'revision': 0, 'messages': False, 'images': False, 'scope': 'future-only'},
                        captureActive=False)
        self.assertEqual(result, expected)
        result['consent']['messages'] = True
        result['capabilities']['approve'] = True
        self.assertEqual(self.read(fresh=True), expected)

    def test_enable_and_revoke_survive_fresh_api_state(self):
        self.assertTrue(hasattr(self.policy(), 'update_consent'), 'Consent updates are missing.')
        enabled = self.update(self.body(images=True))
        self.assertEqual(enabled['consent'], {'revision': 1, 'messages': True,
                                             'images': True, 'scope': 'future-only'})
        self.assertFalse(enabled['captureActive'])
        self.assertEqual(self.read(fresh=True), enabled)
        revoked = self.update(self.body(revision=1, messages=False))
        self.assertEqual(revoked['consent'], {'revision': 2, 'messages': False,
                                             'images': False, 'scope': 'future-only'})
        self.assertEqual(self.read(fresh=True), revoked)

    def test_stale_revision_cannot_overwrite_a_revocation(self):
        self.update(self.body())
        revoked = self.update(self.body(revision=1, messages=False))
        before = self.state.path.read_bytes()
        with patch.object(self.state, 'save', wraps=self.state.save) as save:
            with self.assertRaises(AccountError) as error:
                self.update(self.body(revision=1, images=True))
            save.assert_not_called()
        self.assertEqual(error.exception.status, 409)
        self.assertEqual(self.state.path.read_bytes(), before)
        self.assertEqual(self.read(fresh=True), revoked)

    def test_installation_must_match_exactly_without_normalization(self):
        self.rejected(lambda: self.update(self.body(installationId='other-installation')), 409)
        for value in ('install-one\n', ' install-one', 'x' * 101, '', 'é', None, 1, True, [], {}):
            with self.subTest(value=value):
                self.rejected(lambda: self.update(self.body(installationId=value)), 400)

    def test_only_well_formed_server_hermes_bindings_are_accepted(self):
        invalid = [[], {}, {**self.binding, 'extra': 'private-value'},
                   {**self.binding, 'tool': 'claude'}]
        for field in ('id', 'installationId', 'controllerId', 'deviceId'):
            for value in ('', 'bad id', 'good\n', 'x' * 101, 'é', None, 1, True, [], {}):
                invalid.append({**self.binding, field: value})
        for value in (True, False, -1, 2**53, 1.0, '1', None):
            invalid.append({**self.binding, 'deviceRevision': value})
        for field in self.binding:
            invalid.append({k: v for k, v in self.binding.items() if k != field})
        for binding in invalid:
            with self.subTest(binding=binding):
                self.rejected(lambda: self.read(binding))
                self.rejected(lambda: self.update(self.body(), binding))
        valid = {**self.binding, 'id': 'A_-9' + 'x' * 96, 'installationId': 'y' * 100}
        self.assertEqual(self.read(valid)['id'], valid['id'])

    def test_binding_requires_current_controller_owner_and_device_revision(self):
        for binding in ({**self.binding, 'controllerId': 'foreign'},
                        {**self.binding, 'deviceId': 'absent'},
                        {**self.binding, 'deviceRevision': 2}):
            with self.subTest(binding=binding):
                self.rejected(lambda: self.read(binding), 409)
                self.rejected(lambda: self.update(self.body(), binding), 409)
        original = copy.deepcopy(self.state.value)
        for edit in (
            lambda s: s.pop('owner'), lambda s: s.update(owner={}),
            lambda s: s.update(owner={'username': 'fixture-owner'}),
            lambda s: s.pop('ownerWorkspace'), lambda s: s.update(ownerWorkspace=[]),
            lambda s: s['ownerWorkspace'].update(configuration=None),
            lambda s: s['ownerWorkspace']['configuration'].update(devices=[]),
            lambda s: s['ownerWorkspace']['configuration']['devices'][0].update(revision=True),
            lambda s: s['ownerWorkspace']['configuration']['devices'].append(
                copy.deepcopy(s['ownerWorkspace']['configuration']['devices'][0])),
        ):
            with self.state.transaction():
                self.state.value = copy.deepcopy(original)
                edit(self.state.value)
                self.state.save()
            self.rejected(lambda: self.read())
            self.rejected(lambda: self.update(self.body()))
        for revision in (None, True, False, 0, -1, 1.0, '1', 2**53):
            with self.subTest(workspace_revision=revision):
                with self.state.transaction():
                    self.state.value = copy.deepcopy(original)
                    self.state.value['ownerWorkspace']['revision'] = revision
                    self.state.save()
                self.rejected(lambda: self.read(), 409)
                self.rejected(lambda: self.update(self.body()), 409)

    def test_only_explicit_advertised_read_capabilities_can_be_enabled(self):
        for value in (False, 0, 1, 'true', None, [], {}):
            with self.subTest(value=value):
                caps = {'messages': value, 'images': True, 'reply': True, 'approve': True}
                self.rejected(lambda: self.update(self.body(), capabilities=caps), 409)
                self.assertIs(self.read(capabilities=caps)['capabilities']['messages'], False)
                caps = {'messages': True, 'images': value}
                self.rejected(lambda: self.update(self.body(images=True), capabilities=caps), 409)
                self.assertIs(self.read(capabilities=caps)['capabilities']['images'], False)
        self.rejected(lambda: self.update(self.body(), capabilities={}), 409)
        self.assertEqual(self.read(capabilities={})['capabilities'],
                         {'messages': False, 'images': False, 'reply': False, 'approve': False})
        self.update(self.body(images=True))
        revoked = self.update(self.body(revision=1, messages=False), capabilities={})
        self.assertFalse(revoked['consent']['messages'])
        self.assertFalse(revoked['consent']['images'])
        self.assertEqual(self.read(capabilities={}, fresh=True), revoked)

    def test_owner_password_reset_invalidates_consent_and_old_expected_revision(self):
        enabled = self.update(self.body(images=True))
        reset_owner_password(self.state, 'fixture replacement password only')
        self.rejected(lambda: self.update(self.body(revision=1, images=True)), 409)
        current = self.read(fresh=True)
        self.assertEqual(current['consent'], {'revision': 2, 'messages': False,
                                             'images': False, 'scope': 'future-only'})
        self.assertEqual(self.read(fresh=True), current)
        renewed = self.update(self.body(revision=2))
        self.assertEqual(renewed['consent']['revision'], 3)
        self.assertTrue(renewed['consent']['messages'])
        self.assertNotEqual(enabled, renewed)
        with self.state.transaction():
            self.state.value['owner']['username'] = 'different-owner'
            self.state.save()
        self.assertFalse(self.read(fresh=True)['consent']['messages'])
        self.rejected(lambda: self.update(self.body(revision=3)), 409)

    def test_complete_device_identity_invalidates_consent_even_with_unchanged_revision(self):
        self.update(self.body(images=True))
        with self.state.transaction():
            self.state.value['ownerWorkspace']['configuration']['devices'][0]['host'] = 'replacement.example'
            self.state.save()
        self.rejected(lambda: self.update(self.body(revision=1)), 409)
        current = self.read(fresh=True)
        self.assertEqual(current['consent'], {'revision': 2, 'messages': False,
                                             'images': False, 'scope': 'future-only'})
        self.assertEqual(self.read(fresh=True), current)

    def test_legacy_consent_without_incarnation_is_invalidated_not_reset_or_reused(self):
        self.update(self.body(images=True))
        with self.state.transaction():
            self.state.value['aiConnectionConsent'][self.binding['id']].pop('device')
            self.state.save()
        self.rejected(lambda: self.update(self.body(revision=1)), 409)
        current = self.read(fresh=True)
        self.assertEqual(current['consent'], {'revision': 2, 'messages': False,
                                             'images': False, 'scope': 'future-only'})
        self.assertEqual(self.read(fresh=True), current)
        self.assertEqual(self.update(self.body(revision=2))['consent']['revision'], 3)

    def test_full_binding_rebind_resets_only_that_connection_and_blocks_replay(self):
        other = {**self.binding, 'id': 'hermes-two', 'installationId': 'install-two'}
        other_result = self.update(self.body(installationId='install-two'), other)
        with self.state.transaction():
            devices = self.state.value['ownerWorkspace']['configuration']['devices']
            devices.append({**devices[0], 'id': 'laptop'})
            self.state.save()
        self.update(self.body(images=True))
        baseline = copy.deepcopy(self.state.value)
        for changes in ({'installationId': 'replacement'}, {'deviceId': 'laptop'},
                        {'deviceRevision': 2}, {'controllerId': 'replacement-controller'}):
            with self.subTest(changes=changes):
                with self.state.transaction():
                    self.state.value = copy.deepcopy(baseline)
                    if 'deviceRevision' in changes:
                        self.state.value['ownerWorkspace']['configuration']['devices'][0]['revision'] = 2
                    if 'controllerId' in changes:
                        self.state.value['controllerId'] = changes['controllerId']
                    self.state.save()
                rebound = {**self.binding, **changes}
                self.rejected(lambda: self.update(self.body(
                    revision=1, installationId=rebound['installationId']), rebound), 409)
                projected = self.read(rebound, fresh=True)
                self.assertEqual(projected['consent'], {'revision': 2, 'messages': False,
                                                       'images': False, 'scope': 'future-only'})
                self.assertEqual(self.read(rebound, fresh=True), projected)
                self.rejected(lambda: self.update(self.body(revision=1), rebound), 409)
                renewed = self.update(self.body(revision=2, installationId=rebound['installationId']), rebound)
                self.assertEqual(renewed['consent']['revision'], 3)
                self.assertTrue(renewed['consent']['messages'])
                self.assertEqual(self.read(rebound, fresh=True), renewed)
                if changes == {'installationId': 'replacement'}:
                    self.rejected(lambda: self.update(self.body(revision=3), rebound), 409)
                    restored = self.read(self.binding, fresh=True)
                    self.assertFalse(restored['consent']['messages'])
                    self.assertEqual(restored['consent']['revision'], 4)
                    self.assertEqual(self.read(other, fresh=True), other_result)
                with self.state.transaction():
                    self.assertEqual(self.state.value['aiConnectionConsent']['hermes-two'],
                                     baseline['aiConnectionConsent']['hermes-two'])

    def test_first_read_pins_off_revision_so_unsubmitted_draft_cannot_follow_rebind(self):
        first = self.read()
        self.assertEqual(first['consent']['revision'], 0)
        before = self.state.path.read_bytes()
        with patch.object(self.state, 'save', wraps=self.state.save) as save:
            self.assertEqual(self.read(), first)
            save.assert_not_called()
        self.assertEqual(self.state.path.read_bytes(), before)
        with self.state.transaction():
            self.state.value['ownerWorkspace']['configuration']['devices'][0]['revision'] = 2
            self.state.save()
        rebound = {**self.binding, 'deviceRevision': 2}
        self.rejected(lambda: self.update(self.body(revision=0), rebound), 409)
        self.assertEqual(self.read(rebound, fresh=True)['consent']['revision'], 1)
        reset_owner_password(self.state, 'fixture reset while no consent exists')
        self.rejected(lambda: self.update(self.body(revision=1), rebound), 409)
        self.assertEqual(self.read(rebound, fresh=True)['consent']['revision'], 2)

    def test_failed_atomic_replace_rolls_back_memory_and_preserves_durable_state(self):
        for initial in (True, False):
            with self.subTest(initial=initial):
                if not initial:
                    self.update(self.body(images=True))
                before = self.state.path.read_bytes()
                memory = copy.deepcopy(self.state.value)
                revision = 0 if initial else 1
                with patch('api.os.replace', side_effect=OSError('private fixture path')):
                    with self.assertRaises(AccountError) as error:
                        try:
                            self.update(self.body(revision=revision, messages=False))
                        except OSError:
                            self.fail('Storage failure was not translated to bounded AccountError.')
                self.assertEqual(error.exception.status, 503)
                self.assertNotIn('private', str(error.exception))
                self.assertEqual(self.state.value, memory)
                self.assertEqual(self.state.path.read_bytes(), before)
                fresh = ApiState(self.state.path)
                self.assertEqual(fresh.value, memory)
                self.assertEqual(list(self.state.path.parent.glob('.state-*')), [])
        rebound = {**self.binding, 'installationId': 'replacement'}
        before = self.state.path.read_bytes()
        memory = copy.deepcopy(self.state.value)
        with patch.object(self.state, 'save', side_effect=OSError('fixture disk full')):
            with self.assertRaises(AccountError):
                self.read(rebound)
        self.assertEqual(self.state.value, memory)
        self.assertEqual(self.state.path.read_bytes(), before)
        self.assertFalse(self.read(rebound, fresh=True)['consent']['messages'])

    def test_registry_storage_is_bounded_without_evicting_other_device_consents(self):
        with self.state.transaction():
            devices = self.state.value['ownerWorkspace']['configuration']['devices']
            devices.append({**devices[0], 'id': 'laptop'})
            self.state.save()
        bindings = [{**self.binding, 'id': f'hermes-{i}', 'installationId': f'install-{i}',
                     'deviceId': 'hub' if i % 2 else 'laptop'} for i in range(32)]
        for binding in bindings:
            self.update(self.body(installationId=binding['installationId']), binding)
        self.rejected(lambda: self.update(self.body()), 409)
        self.rejected(lambda: self.read(), 409)
        self.assertEqual(len(ApiState(self.state.path).value['aiConnectionConsent']), 32)
        before = copy.deepcopy(self.state.value)
        self.update(self.body(revision=1, messages=False, installationId='install-0'), bindings[0])
        expected_other = {k: v for k, v in before['aiConnectionConsent'].items() if k != 'hermes-0'}
        fresh = ApiState(self.state.path).value
        self.assertEqual({k: v for k, v in fresh['aiConnectionConsent'].items() if k != 'hermes-0'},
                         expected_other)
        self.assertEqual({k: v for k, v in fresh.items() if k != 'aiConnectionConsent'},
                         {k: v for k, v in before.items() if k != 'aiConnectionConsent'})
        self.assertFalse(self.read(bindings[0], fresh=True)['consent']['messages'])
        self.assertTrue(self.read(bindings[1], fresh=True)['consent']['messages'])

    def test_revision_never_wraps_or_exceeds_javascript_safe_integer(self):
        self.update(self.body())
        maximum = 2**53 - 1
        with self.state.transaction():
            self.state.value['aiConnectionConsent'][self.binding['id']]['revision'] = maximum - 1
            self.state.save()
        latest = self.update(self.body(revision=maximum - 1, messages=False))
        self.assertEqual(latest['consent']['revision'], maximum)
        self.assertEqual(self.read(fresh=True), latest)
        self.rejected(lambda: self.update(self.body(revision=maximum)), 409)
        rebound = {**self.binding, 'installationId': 'replacement'}
        self.rejected(lambda: self.read(rebound), 409)
        self.rejected(lambda: self.update(self.body(
            revision=maximum, installationId='replacement'), rebound), 409)

    def test_malformed_persisted_consent_fails_closed_without_resetting_revision(self):
        self.update(self.body())
        original = copy.deepcopy(self.state.value)
        entry = original['aiConnectionConsent'][self.binding['id']]
        invalid_entries = [None, [], {}, {**entry, 'revision': -1}, {**entry, 'revision': True},
                           {**entry, 'revision': 2**53}, {**entry, 'messages': 1},
                           {**entry, 'images': 'true'}, {**entry, 'scope': 'all-history'},
                           {**entry, 'messages': False, 'images': True},
                           {**entry, 'owner': 'bad'}, {**entry, 'binding': {}},
                           {**entry, 'binding': {**self.binding, 'id': 'other'}},
                           {**entry, 'extra': 'private-value'}]
        invalid_entries.extend({**entry, 'device': value}
                               for value in (None, True, 1, [], {}, '', 'x' * 64, 'a' * 63, 'a' * 64 + '\n'))
        invalid_maps = [None, [], 'private-value', {f'other-{i}': entry for i in range(33)},
                        {'bad id': entry}]
        invalid_maps.extend({self.binding['id']: value} for value in invalid_entries)
        for entries in invalid_maps:
            with self.subTest(entries=entries):
                with self.state.transaction():
                    self.state.value = copy.deepcopy(original)
                    self.state.value['aiConnectionConsent'] = copy.deepcopy(entries)
                    self.state.save()
                self.rejected(lambda: self.read(), 503)
                self.rejected(lambda: self.update(self.body(revision=1, messages=False)), 503)

    def test_invalid_capability_document_is_rejected_before_any_registration_write(self):
        for capabilities in ([], None, 'private-value', True):
            with self.subTest(capabilities=capabilities):
                self.rejected(lambda: self.read(capabilities=capabilities), 503)
                self.rejected(lambda: self.update(self.body(), capabilities=capabilities), 503)
        self.update(self.body())
        rebound = {**self.binding, 'installationId': 'replacement'}
        self.rejected(lambda: self.read(rebound, capabilities=[]), 503)


if __name__ == '__main__':
    unittest.main()
