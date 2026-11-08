"""Protected snapshot contract tests, with private temporary files only."""
import copy
import importlib
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch


def sample():
    now = time.time()
    return {'schemaVersion': 1, 'generation': 'a' * 32, 'connection': 'online',
            'publishedAt': now, 'observedAt': now, 'cursor': 1, 'floor': 0,
            'sessionsTruncated': False, 'eventsTruncated': False,
            'sessions': [{'id': 'b' * 64, 'label': 'Session', 'lifecycle': 'finished',
                          'status': 'unknown', 'observedAt': now}],
            'events': [{'cursor': 1, 'type': 'finished', 'sessionId': 'b' * 64,
                        'status': 'unknown', 'observedAt': now}]}


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'snapshot.json'

    def store(self, value):
        self.path.write_text(json.dumps(value))
        self.path.chmod(0o600)

    def module(self):
        self.assertTrue(Path(__file__).with_name('agent_hub.py').exists(), 'snapshot boundary missing')
        return importlib.import_module('agent_hub')

    def test_reader_returns_validated_metadata_and_derived_counts(self):
        mod = self.module()
        value = sample()
        self.store(value)
        reader = mod.SnapshotReader(str(self.path), os.getuid(), 'Agent host')
        view = reader.view()
        self.assertEqual(view['connection'], 'online')
        self.assertFalse(view['stale'])
        self.assertEqual(view['hostLabel'], 'Agent host')
        self.assertEqual(view['counts']['unknown'], 1)
        self.assertEqual(view['counts']['done'], 0)
        self.assertEqual(view['sessions'], value['sessions'])
        self.assertNotIn('events', view)
        self.assertEqual(view['capabilities'], dict.fromkeys(('start', 'send', 'stop', 'approve'), False))

    def test_untrusted_schema_is_rejected_without_echo_or_unbounded_reads(self):
        mod = self.module()
        reader = mod.SnapshotReader(str(self.path), os.getuid())
        variants = []
        for key, value in [('schemaVersion', True), ('generation', '/SECRET'), ('connection', 'SECRET'),
                           ('publishedAt', float('nan')), ('observedAt', -1), ('cursor', True),
                           ('floor', 2), ('sessionsTruncated', 0), ('eventsTruncated', 'false'),
                           ('sessions', [sample()['sessions'][0]] * 65), ('events', [sample()['events'][0]] * 33)]:
            bad = sample(); bad[key] = value; variants.append(bad)
        bad = sample(); bad['secret'] = 'SECRET'; variants.append(bad)
        for key, value in [('id', 'SECRET'), ('label', 'SECRET'), ('lifecycle', 'done'), ('status', 'success'), ('observedAt', False), ('argv', 'SECRET')]:
            bad = sample(); bad['sessions'][0][key] = value; variants.append(bad)
        bad = sample(); bad['sessions'] *= 2; variants.append(bad)
        bad = sample(); bad['events'][0]['message'] = 'SECRET'; variants.append(bad)
        bad = sample(); bad['events'][0]['cursor'] = 2; variants.append(bad)
        bad = sample(); bad['events'][0]['type'] = 'SECRET'; variants.append(bad)
        bad = sample(); bad['events'][0]['status'] = 'SECRET'; variants.append(bad)
        for bad in variants:
            with self.subTest(keys=list(bad)):
                self.store(bad)
                view = reader.view()
                self.assertEqual(view['connection'], 'unconfigured')
                self.assertEqual(view['sessions'], [])
                self.assertNotIn('SECRET', json.dumps(view))
        for raw in [b'{', b'{"schemaVersion":1,"schemaVersion":1}', b'[' * 2000, b'X' * (65536 + 1)]:
            self.path.write_bytes(raw)
            self.assertEqual(reader.view()['connection'], 'unconfigured')

    def test_reader_refuses_symlinks_permissions_special_files_and_races(self):
        mod = self.module()
        reader = mod.SnapshotReader(str(self.path), os.getuid())
        self.store(sample())
        original = self.path.with_name('original.json')
        self.path.rename(original)
        self.path.symlink_to(original)
        self.assertEqual(reader.view()['connection'], 'unconfigured')
        self.path.unlink(); original.rename(self.path)
        for mode in (0o644, 0o660, 0o666):
            self.path.chmod(mode)
            self.assertEqual(reader.view()['connection'], 'unconfigured')
        self.path.chmod(0o600)
        wrong_owner = mod.SnapshotReader(str(self.path), os.getuid() + 1)
        self.assertEqual(wrong_owner.view()['connection'], 'unconfigured')
        os.link(self.path, original)
        self.assertEqual(reader.view()['connection'], 'unconfigured')
        original.unlink()
        self.path.unlink(); os.mkfifo(self.path, 0o600)
        self.assertEqual(reader.view()['connection'], 'unconfigured')
        self.path.unlink(); self.store(sample())
        linkdir = self.path.parent / 'link'
        linkdir.symlink_to(self.path.parent, target_is_directory=True)
        self.assertEqual(mod.SnapshotReader(str(linkdir / self.path.name), os.getuid()).view()['connection'], 'unconfigured')
        self.path.parent.chmod(0o770)
        self.assertEqual(reader.view()['connection'], 'unconfigured')
        self.path.parent.chmod(0o700)
        real_read = os.read
        def replace_during_read(fd, count):
            raw = real_read(fd, count)
            replacement = self.path.with_name('replacement')
            replacement.write_text(json.dumps(sample())); replacement.chmod(0o600)
            os.replace(replacement, self.path)
            return raw
        with patch.object(mod.os, 'read', replace_during_read):
            self.assertEqual(reader.view()['connection'], 'unconfigured')
        self.assertEqual(reader.view()['connection'], 'online')

    def test_absent_offline_stale_and_future_snapshots_are_distinct(self):
        mod = self.module()
        reader = mod.SnapshotReader(str(self.path), os.getuid())
        self.assertEqual(reader.view()['connection'], 'offline')
        for connection in ('online', 'offline', 'incompatible', 'unconfigured'):
            value = sample(); value['connection'] = connection
            self.store(value)
            self.assertEqual(reader.view()['connection'], connection)
            with patch.object(mod.time, 'time', return_value=value['publishedAt'] + 46):
                view = reader.view()
                self.assertTrue(view['stale'])
                self.assertEqual(view['connection'], 'stale' if connection == 'online' else connection)
                self.assertEqual(len(view['sessions']), 1)
        value = sample(); value['publishedAt'] += 100
        self.store(value)
        self.assertEqual(reader.view()['connection'], 'unconfigured')
        value = sample(); value['observedAt'] -= 46
        self.store(value)
        self.assertEqual(reader.view()['connection'], 'stale')

    def test_api_configuration_is_opt_in_strict_and_fail_safe(self):
        mod = self.module()
        self.assertTrue(hasattr(mod, 'load_api_config'), 'API configuration missing')
        with patch.object(mod.os, 'open', side_effect=AssertionError('disabled I/O')):
            self.assertEqual(mod.load_api_config(None).view()['connection'], 'disabled')
        config = self.path.with_name('api.json')
        def load(value):
            config.write_text(json.dumps(value)); config.chmod(0o600)
            return mod.load_api_config(str(config), owner_uid=os.getuid()).view()
        self.assertEqual(load({'enabled': False})['connection'], 'disabled')
        self.store(sample())
        valid = {'enabled': True, 'snapshotPath': str(self.path), 'workerUid': os.getuid(), 'hostLabel': 'Agent host'}
        self.assertEqual(load(valid)['connection'], 'online')
        for key, value in [('enabled', 1), ('workerUid', 0), ('workerUid', True),
                           ('snapshotPath', 'relative'), ('hostLabel', 'SECRET/host'), ('command', 'SECRET')]:
            bad = dict(valid); bad[key] = value
            self.assertEqual(load(bad)['connection'], 'unconfigured')
        config.chmod(0o644)
        self.assertEqual(mod.load_api_config(str(config), owner_uid=os.getuid()).view()['connection'], 'unconfigured')
        self.assertEqual(mod.load_api_config('/absent/config').view()['connection'], 'unconfigured')

    def test_future_observation_times_cannot_claim_fresh_status(self):
        mod = self.module()
        reader = mod.SnapshotReader(str(self.path), os.getuid())
        for target in ('observedAt', 'session', 'event'):
            value = sample()
            if target == 'observedAt': value[target] += 1000
            else: value['sessions' if target == 'session' else 'events'][0]['observedAt'] += 1000
            self.store(value)
            self.assertEqual(reader.view()['connection'], 'unconfigured')

    def test_maximum_inventory_and_feed_fit_the_response_budget(self):
        mod = self.module()
        value = sample()
        value['sessions'] = [dict(value['sessions'][0], id=f'{index:064x}') for index in range(64)]
        value['events'] = [dict(value['events'][0], cursor=index + 1) for index in range(32)]
        value['cursor'] = 32
        self.store(value)
        reader = mod.SnapshotReader(str(self.path), os.getuid())
        self.assertEqual(reader.view()['counts']['total'], 64)
        for response in (reader.response(), reader.response(True)):
            self.assertLess(len(json.dumps(response).encode()), 65536)

    def test_response_projects_freshness_without_mutating_captured_snapshot(self):
        mod = self.module()
        reader = mod.SnapshotReader(str(self.path), os.getuid())
        for events in (False, True):
            with self.subTest(events=events):
                value = sample()
                original = copy.deepcopy(value)
                with patch.object(reader, 'read', return_value=value), \
                     patch.object(mod.time, 'time', return_value=value['publishedAt'] + 31):
                    response = reader.response(events=events)
                self.assertEqual(response['connection'], 'stale')
                self.assertTrue(response['stale'])
                self.assertEqual(value, original)

    def test_huge_json_integer_timestamp_is_rejected_not_raised(self):
        mod = self.module()
        value = sample(); value['publishedAt'] = 10 ** 400
        self.store(value)
        self.assertEqual(mod.SnapshotReader(str(self.path), os.getuid()).view()['connection'], 'unconfigured')


if __name__ == '__main__':
    unittest.main()
