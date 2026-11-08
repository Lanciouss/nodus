"""FIXTURE ONLY: synthetic Agent Hub projection. Never connects to Herdr."""
from agent_hub import STATES, SnapshotReader, empty_snapshot, validate_snapshot

SCENARIOS = ('disabled', 'unconfigured', 'incompatible', 'offline', 'offline-stale',
             'stale', 'online-empty', 'all-statuses', 'truncated')
FIXTURE_NOW = 1700000000.25


def fixture_snapshot(scenario, now):
    """Produce real collector metadata from synthetic inputs, with stable demo IDs."""
    if scenario not in SCENARIOS:
        raise ValueError('Unknown fixture scenario.')
    if scenario in ('disabled', 'unconfigured'):
        return empty_snapshot(scenario)
    publication = now
    if scenario in ('stale', 'offline-stale'):
        now -= 60
    if scenario == 'stale':
        publication = now
    # These constructors are lazy: no transport, subprocess, or publication call.
    from agent_hub_worker import Collector
    from herdr_readonly import Projection
    collector = Collector('', '')
    collector.projection = Projection(clock=lambda: now)
    # Determinism is confined to this fixture; production salts remain random.
    collector.projection._salt = b'agent-hub-FIXTURE-ONLY-v1'
    collector.generation = 'f' * 32
    collector.connection = 'online'
    terminals = [{'address': f't{i}', 'state': 'live', 'status': {'state': status}}
                 for i, status in enumerate(STATES)]
    terminals.append({'address': 'tfinished', 'state': 'finished'})
    if scenario == 'online-empty':
        terminals = []
    elif scenario == 'truncated':
        terminals = [{'address': f't{i}', 'state': 'live'} for i in range(70)]
    collector.projection.snapshot(0, terminals)
    messages = [
        ('created', {'address': 'tx', 'state': 'live'}),
        ('restarted', {'address': 'tx', 'state': 'live'}),
        ('status', {'status': {'state': 'blocked'}}),
        ('finished', {'exitCode': 0}), ('lost', {}), ('removed', {}),
    ]
    address = 'tx'
    if scenario == 'online-empty':
        messages = []
    elif scenario == 'truncated':
        address = 't0'
        messages = [('status', {'status': {'state': 'working' if i % 2 else 'idle'}})
                    for i in range(40)]
    for seq, (kind, data) in enumerate(messages, 1):
        collector.observe({'jsonrpc': '2.0', 'method': 'event', 'params': {
            'seq': seq, 'terminal': address, 'type': kind, 'data': data}})
    if scenario in ('offline', 'offline-stale', 'incompatible'):
        collector.connection = 'offline' if scenario.startswith('offline') else scenario
    value = collector.snapshot()
    value['publishedAt'] = publication
    return validate_snapshot(value)


def fixture_cases():
    """Golden responses; real DTO code runs at a frozen, synthetic epoch."""
    from unittest.mock import patch
    cases = {}
    specs = [(name, name, '') for name in SCENARIOS] + [
        ('reset-generation', 'all-statuses', 'generation=' + 'a' * 32 + '&cursor=0'),
        ('reset-ahead', 'all-statuses', 'generation=' + 'f' * 32 + '&cursor=7'),
        ('reset-below-floor', 'truncated', 'generation=' + 'f' * 32 + '&cursor=0'),
        ('caught-up', 'all-statuses', 'generation=' + 'f' * 32 + '&cursor=6'),
        ('delta', 'all-statuses', 'generation=' + 'f' * 32 + '&cursor=4'),
    ]
    for name, scenario, query in specs:
        snapshot = fixture_snapshot(scenario, FIXTURE_NOW)
        reader = SnapshotReader(None, 0, 'Fixture agent host')
        with patch('agent_hub.time.time', return_value=FIXTURE_NOW), \
             patch.object(reader, 'read', return_value=snapshot):
            cases[name] = {'now': FIXTURE_NOW, 'scenario': scenario, 'snapshot': snapshot,
                           'query': query, 'overview': reader.response(),
                           'events': reader.response(True, query)}
    return cases
