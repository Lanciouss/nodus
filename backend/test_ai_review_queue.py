"""Durable policy tests on isolated real ApiState files."""
import copy
import tempfile
import unittest
from pathlib import Path
from api import ApiState
from owner_accounts import AccountError
import ai_review_queue as queue

NOW = 1800000000000

class ReviewQueueTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.state = ApiState(Path(self.tmp.name) / 'state.json')
        with self.state.transaction():
            self.state.value.update(owner={'username': 'owner', 'salt': 'a' * 32},
                ownerWorkspace={'revision': 1, 'configuration': {'devices': [
                    {'id': 'hub', 'revision': 1, 'host': 'fixture'}]}})
            self.state.save()
        self.body = dict(id='review-1', deviceId='hub', deviceRevision=1, workspaceRevision=1,
                         dueAt=NOW + 1000, prompt='PRIVATE review text')

    def call(self, function, *args, now=NOW):
        with self.state.transaction():
            return function(self.state, *args, now)

    def assert_error(self, status, function, *args, now=NOW):
        before = self.state.path.read_bytes()
        with self.assertRaises(AccountError) as caught:
            self.call(function, *args, now=now)
        self.assertEqual(caught.exception.status, status)
        self.assertEqual(self.state.path.read_bytes(), before)
        return caught.exception.code

    def test_caller_observed_workspace_revision_is_required_and_persisted(self):
        missing = {key: value for key, value in self.body.items() if key != 'workspaceRevision'}
        self.assert_error(400, queue.create_record, missing)
        for value in (None, True, False, 0, -1, 1.0, '1', 2**53, 10**400):
            with self.subTest(value_type=type(value).__name__):
                self.assert_error(400, queue.create_record, {**self.body, 'workspaceRevision': value})
        created = self.call(queue.create_record, self.body)
        self.assertEqual(set(created), set(self.body) | {'state'})
        self.assertEqual(created['workspaceRevision'], 1)
        self.state = ApiState(self.state.path)
        self.assertEqual(self.call(queue.list_records), [created])
        stored = self.state.value['aiReviewQueue']['records']['review-1']
        self.assertEqual(stored['workspaceRevision'], 1)
        self.assertEqual(set(stored), set(self.body) | {'owner', 'device', 'status'})

    def test_strict_create_validation_before_any_write(self):
        variants = [None, [], {}, {**self.body, 'extra': True}]
        for field, values in {
            'id': ['', '../review', 'a' * 101, True, 12],
            'deviceId': ['', 'unknown', None, True],
            'deviceRevision': [True, -1, 1.0, '1', 2**53, 2],
            'dueAt': [True, 0, -1, 1.0, '1', None, 2**53, 10**400, NOW + 90*86400000 + 1],
            'prompt': ['', 'x'*4001, None, True, []],
        }.items():
            variants.extend({**self.body, field: value} for value in values)
        for body in variants:
            with self.subTest(body_type=type(body).__name__):
                expected = 409 if isinstance(body, dict) and (body.get('deviceId') == 'unknown' or body.get('deviceRevision') == 2) else 400
                self.assert_error(expected, queue.create_record, body)
        self.assertEqual(self.call(queue.create_record, self.body)['state'], 'scheduled')
        stored = ApiState(self.state.path).value['aiReviewQueue']
        self.assertEqual(stored['schemaVersion'], 1)
        self.assertEqual(len(stored['records']['review-1']['owner']), 64)
        self.assertNotIn('a'*32, str(stored))

    def test_workspace_revision_mismatch_is_not_rebound_to_current_workspace(self):
        self.assert_error(409, queue.create_record, {**self.body, 'workspaceRevision': 2})
        self.assert_error(409, queue.create_record, {**self.body, 'workspaceRevision': queue.MAX_SAFE_INT})
        with self.state.transaction():
            self.state.value['ownerWorkspace']['revision'] = 2
            self.state.save()
        self.assert_error(409, queue.create_record, self.body)

    def test_terminal_retry_keeps_original_revision_after_workspace_change(self):
        for action, status in (('cancel', 'canceled'), ('acknowledge', 'acknowledged')):
            body = {**self.body, 'id': action, 'dueAt': NOW}
            self.call(queue.create_record, body)
            self.call(queue.transition_record, action, action)
        with self.state.transaction():
            self.state.value['ownerWorkspace']['revision'] = 2
            self.state.save()
        for action, status in (('cancel', 'canceled'), ('acknowledge', 'acknowledged')):
            body = {**self.body, 'id': action, 'dueAt': NOW}
            before = self.state.path.read_bytes()
            row = self.call(queue.create_record, body)
            self.assertEqual(row['state'], status)
            self.assertEqual(row['workspaceRevision'], 1)
            self.assertNotIn('prompt', row)
            self.assertEqual(self.call(queue.transition_record, action, action), row)
            self.assertEqual(self.state.path.read_bytes(), before)
            self.assert_error(409, queue.create_record, {**body, 'workspaceRevision': 2})

    def test_changed_owner_and_device_cannot_receive_stale_prompt(self):
        self.call(queue.create_record, self.body)
        with self.state.transaction():
            self.state.value['owner']['salt'] = 'b' * 32
            self.state.save()
        self.assertEqual(self.call(queue.list_records), [])
        self.assert_error(409, queue.create_record, self.body)

    def test_full_store_keeps_terminal_tombstones_and_refuses_new_ids(self):
        for number in range(128):
            body = {**self.body, 'id': 'review-' + str(number)}
            self.call(queue.create_record, body)
            self.call(queue.transition_record, body['id'], 'cancel')
        before = self.state.path.read_bytes()
        self.assertEqual(self.call(queue.create_record, self.body)['state'], 'canceled')
        self.assertEqual(self.state.path.read_bytes(), before)
        self.assert_error(409, queue.create_record, {**self.body, 'id': 'overflow'})
        self.assertEqual(len(ApiState(self.state.path).value['aiReviewQueue']['records']), 128)

    def test_malformed_store_is_unavailable_without_writes(self):
        self.call(queue.create_record, self.body)
        good = copy.deepcopy(self.state.value['aiReviewQueue'])
        invalid = [None, [], {}, {'schemaVersion': True, 'records': {}},
                   {'schemaVersion': 2, 'records': {}}, {'schemaVersion': 1, 'records': []},
                   {**good, 'extra': 1}]
        missing_revision = copy.deepcopy(good)
        del missing_revision['records']['review-1']['workspaceRevision']
        invalid.append(missing_revision)
        for key, value in [('owner', 'bad'), ('device', 'bad'), ('status', 'due'),
                           ('prompt', ''), ('dueAt', True), ('deviceRevision', -1),
                           ('workspaceRevision', 0), ('workspaceRevision', True),
                           ('workspaceRevision', 1.0), ('workspaceRevision', 2**53),
                           ('id', 'mismatch'), ('extra', 1)]:
            item = copy.deepcopy(good)
            item['records']['review-1'][key] = value
            invalid.append(item)
        for data in invalid:
            with self.subTest(data_type=type(data).__name__):
                with self.state.transaction():
                    self.state.value['aiReviewQueue'] = data
                    self.state.save()
                self.assert_error(503, queue.list_records)
                self.assert_error(503, queue.create_record, self.body)
                self.assert_error(503, queue.transition_record, 'review-1', 'cancel')

    def test_atomic_save_failure_rolls_back_first_create_and_transition(self):
        from unittest.mock import patch
        from api import os
        for existing in (False, True):
            if existing:
                self.call(queue.create_record, self.body)
            before = copy.deepcopy(self.state.value)
            disk = self.state.path.read_bytes()
            with patch.object(os, 'replace', side_effect=OSError('PRIVATE write failure')):
                with self.assertRaises(AccountError) as caught:
                    if existing:
                        self.call(queue.transition_record, 'review-1', 'cancel')
                    else:
                        self.call(queue.create_record, self.body)
                self.assertEqual(caught.exception.status, 503)
                self.assertNotIn('PRIVATE', str(caught.exception))
                self.assertEqual(self.state.value, before)
                self.assertEqual(self.state.path.read_bytes(), disk)
            self.assertEqual(ApiState(self.state.path).value, before)
            self.assertEqual(list(self.state.path.parent.glob('.state-*')), [])

    def test_unknown_transition_is_not_an_acknowledgment(self):
        self.call(queue.create_record, {**self.body, 'dueAt': NOW})
        self.assert_error(400, queue.transition_record, 'review-1', 'execute')

    def test_device_removal_or_hidden_change_never_exposes_prompt(self):
        self.call(queue.create_record, self.body)
        original = copy.deepcopy(self.state.value['ownerWorkspace'])
        for change in ('removed', 'host', 'duplicate', 'malformed'):
            with self.state.transaction():
                workspace = copy.deepcopy(original)
                devices = workspace['configuration']['devices']
                if change == 'removed': devices.clear()
                if change == 'host': devices[0]['host'] = 'rebound'
                if change == 'duplicate': devices.append(copy.deepcopy(devices[0]))
                if change == 'malformed': workspace['configuration'] = None
                self.state.value['ownerWorkspace'] = workspace
                self.state.save()
            row = self.call(queue.list_records, now=NOW + 1000)[0]
            self.assertEqual(row['state'], 'invalidated')
            self.assertNotIn('prompt', row)
            self.assert_error(409, queue.transition_record, 'review-1', 'acknowledge', now=NOW+1000)

    def test_time_boundaries_unicode_and_detached_projection(self):
        for number, due in enumerate((1, NOW, NOW + queue.MAX_FUTURE_MS)):
            row = self.call(queue.create_record, {**self.body, 'id': str(number),
                'dueAt': due, 'prompt': '📝' * 4000})
            self.assertEqual(row['state'], 'due' if due <= NOW else 'scheduled')
            row['prompt'] = 'mutated'
        rows = self.call(queue.list_records)
        self.assertEqual([row['id'] for row in rows], ['0', '1', '2'])
        self.assertTrue(all(row['prompt'] == '📝' * 4000 for row in rows))

    def test_noop_retries_do_not_call_save_and_retired_owner_capacity_is_retained(self):
        from unittest.mock import patch
        self.call(queue.create_record, self.body)
        with patch.object(self.state, 'save', side_effect=AssertionError('unexpected write')):
            self.call(queue.create_record, self.body)
            self.call(queue.list_records)
        self.call(queue.transition_record, 'review-1', 'cancel')
        with patch.object(self.state, 'save', side_effect=AssertionError('unexpected write')):
            self.call(queue.create_record, self.body)
            self.call(queue.transition_record, 'review-1', 'cancel')
        with self.state.transaction():
            self.state.value['owner']['salt'] = 'c' * 32
            self.state.save()
        self.assertEqual(self.call(queue.list_records), [])
        self.assert_error(404, queue.transition_record, 'review-1', 'cancel')
        self.assert_error(409, queue.create_record, self.body)
        self.assertEqual(len(ApiState(self.state.path).value['aiReviewQueue']['records']), 1)
