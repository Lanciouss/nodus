"""Generate the read-only wire contract and synthetic DTO fixtures; no core I/O."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'backend'))
from agent_hub import EVENT_TYPES, STATES
from agent_hub_dev import fixture_cases


def record(properties):
    return {'type': 'object', 'additionalProperties': False,
            'required': list(properties), 'properties': properties}


def ref(name):
    return {'$ref': '#/$defs/' + name}


def nullable(value):
    return {'anyOf': [value, {'type': 'null'}]}


def schema():
    number = {'type': 'number', 'minimum': 0, 'exclusiveMaximum': 2 ** 53}
    integer = {'type': 'integer', 'minimum': 0, 'exclusiveMaximum': 2 ** 53}
    generation = nullable({'type': 'string', 'pattern': '^[a-f0-9]{32}$'})
    identity = {'type': 'string', 'pattern': '^[a-f0-9]{64}$'}
    boolean = {'type': 'boolean'}
    connection = {'enum': ['disabled', 'unconfigured', 'incompatible', 'offline', 'stale', 'online']}
    common = {'schemaVersion': {'const': 1, 'type': 'integer'},
              'generation': generation, 'connection': connection,
              'stale': boolean, 'cursor': integer, 'floor': integer,
              'eventsTruncated': boolean}
    definitions = {
        'Status': {'enum': list(STATES)},
        'Session': record({'id': identity, 'label': {'const': 'Session'},
            'lifecycle': {'enum': ['live', 'finished']}, 'status': ref('Status'),
            'observedAt': number}),
        'Event': record({'cursor': integer, 'type': {'enum': list(EVENT_TYPES)},
            'sessionId': identity, 'status': ref('Status'), 'observedAt': number}),
        'Counts': record({key: {'type': 'integer', 'minimum': 0, 'maximum': 64}
            for key in ('total', 'live', 'finished') + STATES}),
        'Capabilities': record({key: {'type': 'boolean', 'const': False}
            for key in ('start', 'send', 'stop', 'approve')}),
    }
    definitions['Overview'] = record(common | {
        'publishedAt': nullable(number), 'observedAt': nullable(number),
        'sessionsTruncated': boolean, 'sessions': {'type': 'array', 'maxItems': 64, 'items': ref('Session')},
        'counts': ref('Counts'), 'hostLabel': {'type': 'string', 'minLength': 1, 'maxLength': 32,
            'pattern': '^[A-Za-z0-9][A-Za-z0-9 -]{0,31}$'}, 'capabilities': ref('Capabilities')})
    definitions['Events'] = record(common | {
        'reset': boolean, 'events': {'type': 'array', 'maxItems': 32, 'items': ref('Event')}})
    definitions['Error'] = record({'error': record({
        'code': {'type': 'string', 'minLength': 1},
        'message': {'type': 'string', 'minLength': 1}})})
    return {'$schema': 'https://json-schema.org/draft/2020-12/schema',
            'title': 'Nodus Agent Hub v1 read-only responses', '$defs': definitions,
            'oneOf': [ref('Overview'), ref('Events'), ref('Error')]}


def openapi():
    paths = {}
    for path, definition in (('/v1/agent-hub', 'Overview'), ('/v1/agent-hub/events', 'Events')):
        responses = {}
        for status, description in {
            '200': 'Owner-authorized metadata; disabled/offline remain successful reads.',
            '400': 'Invalid target or query.', '401': 'Missing, expired or revoked session.',
            '403': 'Owner session required; legacy pairing denied.', '404': 'Unknown endpoint.',
            '405': 'Read-only endpoint.', '408': 'Request timeout.',
            '500': 'Controller failure.', '503': 'Request capacity or optional module unavailable.'}.items():
            responses[status] = {'description': description,
                'headers': {'Cache-Control': {'schema': {'type': 'string', 'const': 'no-store'}}},
                'content': {'application/json': {'schema': {
                    '$ref': 'agent-hub-v1.schema.json#/$defs/' + (definition if status == '200' else 'Error')}}}}
        operation = {'operationId': 'agentHub' + definition,
            'security': [{'OwnerBearer': []}], 'responses': responses,
            'description': 'Same-origin, read-only, bounded polling. No commands, terminal contents or provider calls. Reauthorization follows protected snapshot I/O.'}
        if definition == 'Events':
            operation['description'] += ' Supply both generation and cursor or neither. Reset replaces local history. Cursor counts safe events, not Herdr sequence numbers.'
            operation['parameters'] = [
                {'name': 'generation', 'in': 'query', 'required': False,
                 'schema': {'type': 'string', 'pattern': '^[a-f0-9]{32}$'}},
                {'name': 'cursor', 'in': 'query', 'required': False,
                 'schema': {'type': 'string', 'pattern': '^(0|[1-9][0-9]{0,15})$'},
                 'description': 'Canonical nonnegative integer below 2^53. Both query fields or neither; no duplicates; total query length at most 160.'}]
        paths[path] = {'get': operation}
    return {'openapi': '3.1.0', 'info': {'title': 'Nodus Agent Hub', 'version': '1.0.0'},
            'paths': paths, 'components': {'securitySchemes': {'OwnerBearer': {
                'type': 'http', 'scheme': 'bearer',
                'description': 'Existing Nodus owner session only. Never place credentials in a URL. Legacy pairing tokens are not sufficient.'}}}}


def artifacts():
    return {'agent-hub-v1.schema.json': schema(), 'agent-hub-v1.openapi.json': openapi(),
            'agent-hub-v1.fixtures.json': {'fixtureOnly': True,
                'description': 'Synthetic metadata and frozen time; no Herdr socket, provider, installed state or credentials.',
                'cases': fixture_cases()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    for name, value in artifacts().items():
        target = Path(__file__).with_name(name)
        raw = json.dumps(value, indent=2, allow_nan=False) + '\n'
        if args.check:
            if not target.is_file() or target.read_text() != raw:
                raise SystemExit('Contract artifact is absent or stale: ' + name)
        else:
            target.write_text(raw)
    print('Contract artifacts match.' if args.check else 'Generated synthetic contract artifacts.')


if __name__ == '__main__':
    main()
