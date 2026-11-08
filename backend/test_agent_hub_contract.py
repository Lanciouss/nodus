"""Executable DTO/fixture contract; synthetic inputs only, no core connection."""
import importlib.util
import unittest
from unittest.mock import patch


class ProjectionFixtureTests(unittest.TestCase):
    def test_all_statuses_are_generated_by_real_metadata_projection(self):
        self.assertIsNotNone(importlib.util.find_spec('agent_hub_dev'),
                             'Missing fixture-only DTO generator')
        from agent_hub_dev import fixture_snapshot
        from agent_hub import SnapshotReader, STATES, EVENT_TYPES, validate_snapshot
        from agent_hub_worker import Collector
        with patch('herdr_readonly.ReadOnlyClient._connect', side_effect=AssertionError('core access')), \
             patch.object(Collector, 'observe', autospec=True, wraps=None) as observe:
            # Record calls while preserving the real collector implementation below.
            observe.side_effect = ORIGINAL_OBSERVE
            snapshot = fixture_snapshot('all-statuses', 1700000000.25)
        self.assertEqual(observe.call_count, 6)
        validate_snapshot(snapshot)
        with patch('agent_hub.time.time', return_value=1700000000.25):
            overview = SnapshotReader(None, 0).view(snapshot)
        self.assertEqual(set(s['status'] for s in overview['sessions']), set(STATES))
        self.assertEqual(set(e['type'] for e in snapshot['events']), set(EVENT_TYPES))
        self.assertEqual(overview['counts']['total'], 7)
        self.assertEqual(overview['counts']['unknown'], 2)
        self.assertEqual(overview['counts']['finished'], 1)
        self.assertTrue(all(s['label'] == 'Session' for s in overview['sessions']))
        self.assertEqual(overview['capabilities'], dict.fromkeys(('start', 'send', 'stop', 'approve'), False))
        self.assertEqual(snapshot, fixture_snapshot('all-statuses', 1700000000.25))

    def test_scenario_matrix_projects_states_bounds_and_cursor_semantics(self):
        import agent_hub_dev as dev
        self.assertTrue(hasattr(dev, 'fixture_cases'), 'Missing full fixture matrix')
        from agent_hub import validate_snapshot
        cases = dev.fixture_cases()
        self.assertEqual(set(cases), {
            'disabled', 'unconfigured', 'incompatible', 'offline', 'offline-stale',
            'stale', 'online-empty', 'all-statuses', 'truncated',
            'reset-generation', 'reset-ahead', 'reset-below-floor', 'caught-up', 'delta'})
        expected_connections = {'disabled': 'disabled', 'unconfigured': 'unconfigured',
            'incompatible': 'incompatible', 'offline': 'offline', 'offline-stale': 'offline',
            'stale': 'stale', 'online-empty': 'online'}
        for name, case in cases.items():
            with self.subTest(case=name):
                snapshot = case['snapshot']
                if snapshot['generation'] is not None:
                    validate_snapshot(snapshot)
                with patch('agent_hub.time.time', return_value=case['now']):
                    from agent_hub import SnapshotReader
                    reader = SnapshotReader(None, 0, 'Fixture agent host')
                    with patch.object(reader, 'read', return_value=snapshot):
                        self.assertEqual(case['overview'], reader.response())
                        self.assertEqual(case['events'], reader.response(True, case['query']))
                if name in expected_connections:
                    self.assertEqual(case['overview']['connection'], expected_connections[name])
        truncated = cases['truncated']
        self.assertEqual(len(truncated['overview']['sessions']), 64)
        self.assertEqual(len(truncated['events']['events']), 32)
        self.assertTrue(truncated['overview']['sessionsTruncated'])
        self.assertTrue(truncated['events']['eventsTruncated'])
        self.assertTrue(cases['offline-stale']['overview']['stale'])
        self.assertFalse(cases['offline']['overview']['stale'])
        for name in ('reset-generation', 'reset-ahead', 'reset-below-floor'):
            self.assertTrue(cases[name]['events']['reset'])
        self.assertFalse(cases['caught-up']['events']['reset'])
        self.assertEqual(cases['caught-up']['events']['events'], [])
        self.assertFalse(cases['delta']['events']['reset'])
        self.assertEqual([e['cursor'] for e in cases['delta']['events']['events']], [5, 6])


class MachineContractTests(unittest.TestCase):
    def test_versioned_schema_openapi_and_generated_fixtures_match_real_dtos(self):
        import json
        import sys
        from pathlib import Path
        root = Path(__file__).resolve().parents[1] / 'docs' / 'api'
        schema_path = root / 'agent-hub-v1.schema.json'
        self.assertTrue(schema_path.is_file(), 'Missing versioned machine-readable schema')
        sys.path.insert(0, str(root))
        self.addCleanup(sys.path.remove, str(root))
        import generate_agent_hub_contract as generator
        from jsonschema import Draft202012Validator
        artifacts = generator.artifacts()
        self.assertEqual(set(artifacts), {'agent-hub-v1.schema.json',
            'agent-hub-v1.openapi.json', 'agent-hub-v1.fixtures.json'})
        for name, expected in artifacts.items():
            self.assertEqual(json.loads((root / name).read_text()), expected, name)
        schema = artifacts['agent-hub-v1.schema.json']
        Draft202012Validator.check_schema(schema)
        definitions = schema['$defs']
        self.assertEqual(set(definitions['Status']['enum']), set(__import__('agent_hub').STATES))
        self.assertEqual(set(definitions['Event']['properties']['type']['enum']),
                         set(__import__('agent_hub').EVENT_TYPES))
        for case in artifacts['agent-hub-v1.fixtures.json']['cases'].values():
            for key, definition in [('overview', 'Overview'), ('events', 'Events')]:
                validator = Draft202012Validator(schema | {'$ref': '#/$defs/' + definition})
                validator.validate(case[key])
                # Guard against schemas which permit private or invented DTO fields.
                with self.assertRaises(__import__('jsonschema').ValidationError):
                    validator.validate(case[key] | {'terminalText': 'not allowed'})
        spec = artifacts['agent-hub-v1.openapi.json']
        self.assertEqual(spec['openapi'], '3.1.0')
        self.assertEqual(spec['info']['version'], '1.0.0')
        self.assertEqual(set(spec['paths']), {'/v1/agent-hub', '/v1/agent-hub/events'})
        for path in spec['paths'].values():
            self.assertEqual(set(path), {'get'})
            self.assertEqual(path['get']['security'], [{'OwnerBearer': []}])
            self.assertTrue({'200', '400', '401', '403', '404', '405', '408', '500', '503'}
                            <= set(path['get']['responses']))


# Importing the collector does not connect or start it.
from agent_hub_worker import Collector
ORIGINAL_OBSERVE = Collector.observe

if __name__ == '__main__':
    unittest.main()
