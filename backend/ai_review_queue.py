"""Owner review inbox only. No execution, delivery, notifications or worker.

Times are JavaScript-safe integer Unix epoch milliseconds. Due/scheduled is
computed on reads, not by a background task. Call policy functions only inside
an authenticated caller-owned ApiState transaction.

Contract: GET /v1/ai-review-queue returns {schemaVersion: 1, controllerId,
records: [...]}; POST with exact {id, deviceId, deviceRevision, workspaceRevision,
dueAt, prompt}
returns the same envelope with record instead of records. POST /{id}/cancel and
/{id}/acknowledge require exact {}. All successful calls return 200. IDs match
[A-Za-z0-9_-]{1,100}; deviceRevision is an integer 0..2**53-1; workspaceRevision
is a caller-observed integer 1..2**53-1; dueAt is an integer
1..2**53-1, no more than 90 days ahead when first created (past means due now).
Prompts contain 1..4000 Unicode code points. Read state is scheduled, due,
invalidated, canceled or acknowledged; a stale binding never returns prompt.

Binding includes controller/owner-salt generation and the complete device plus
workspace revision. Capture workspaceRevision from GET /v1/account workspace.revision
when drafting; it must still match after request body I/O. ANY workspace edit
conservatively invalidates pending work,
including appearance edits: device revision one may be reused after deletion.
No prompt is delivered to a device. This is an owner-only manual review inbox.
Acknowledge records review, never approval to execute. No usage-reset guessing.

The controller-wide 128-record cap includes retired owners and terminal records;
there is no TTL, eviction or delete endpoint, so tombstoned IDs cannot replay.
Cancel works on invalidated pending work. Repeated terminal actions are no-ops;
conflicting terminal actions and stale pending creates return 409. Exact current
create retries return the existing record without a write, including terminal
records. Records persist privately in ApiState, including their prompt text.
Auth failures retain 401/403; invalid bodies/targets 400, unknown routes/IDs 404,
wrong methods 405, conflicts/full storage 409, oversized bodies 413, wrong media
415, malformed queue storage or failed atomic saves 503.
"""
import hashlib
import json
import re
import time
from owner_accounts import AccountError


def now_ms():
    return time.time_ns() // 1_000_000


MAX_RECORDS = 128
MAX_SAFE_INT = 2**53 - 1
MAX_FUTURE_MS = 90 * 86400000
FIELDS = {'id', 'deviceId', 'deviceRevision', 'workspaceRevision', 'dueAt', 'prompt'}


def _integer(value, minimum=0):
    return type(value) is int and minimum <= value <= MAX_SAFE_INT


def _id(value):
    return isinstance(value, str) and re.fullmatch(r'[A-Za-z0-9_-]{1,100}', value) is not None


def _valid_payload(body):
    return (isinstance(body, dict) and set(body) == FIELDS
            and _id(body['id']) and _id(body['deviceId'])
            and _integer(body['deviceRevision']) and _integer(body['dueAt'], 1)
            and _integer(body['workspaceRevision'], 1)
            and isinstance(body['prompt'], str) and 1 <= len(body['prompt']) <= 4000)


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def _owner(state):
    owner = state.value.get('owner')
    if (not isinstance(owner, dict) or not isinstance(owner.get('username'), str)
            or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}', owner['username'])
            or not isinstance(owner.get('salt'), str)
            or not re.fullmatch(r'[0-9a-f]{32}', owner['salt'])
            or not _id(state.value.get('controllerId'))):
        raise AccountError(403, 'owner_required', 'A current owner account is required.')
    return _digest([state.value['controllerId'], owner['username'], owner['salt']])


def _device(state, body):
    workspace = state.value.get('ownerWorkspace')
    config = workspace.get('configuration') if isinstance(workspace, dict) else None
    devices = config.get('devices') if isinstance(config, dict) else None
    matches = [row for row in devices if isinstance(row, dict)
               and row.get('id') == body['deviceId']] if isinstance(devices, list) else []
    if (not isinstance(workspace, dict) or not _integer(workspace.get('revision'), 1)
            or workspace['revision'] != body['workspaceRevision']
            or len(matches) != 1 or not _integer(matches[0].get('revision'))
            or matches[0]['revision'] != body['deviceRevision']):
        return None
    # Workspace revisions never rewind via the account API. Device revisions
    # restart at one after deletion, so include this conservative incarnation
    # guard: any workspace update invalidates pending intents, even appearance.
    # The caller's observed revision is checked after body I/O under the lock.
    return _digest([workspace['revision'], matches[0]])


def _dto(state, record, now):
    current = _device(state, record) == record['device']
    status = record['status']
    if status == 'pending':
        status = ('due' if record['dueAt'] <= now else 'scheduled') if current else 'invalidated'
    result = {key: record[key] for key in FIELDS if key != 'prompt' or current}
    return {**result, 'state': status}


def _unavailable():
    return AccountError(503, 'review_unavailable', 'Review storage is unavailable. Try again.')


def _entries(state):
    store = state.value.get('aiReviewQueue', {'schemaVersion': 1, 'records': {}})
    if (not isinstance(store, dict) or set(store) != {'schemaVersion', 'records'}
            or type(store['schemaVersion']) is not int or store['schemaVersion'] != 1
            or not isinstance(store['records'], dict) or len(store['records']) > MAX_RECORDS):
        raise _unavailable()
    for identifier, row in store['records'].items():
        if (not isinstance(row, dict) or set(row) != FIELDS | {'owner', 'device', 'status'}
                or not _valid_payload({key: row[key] for key in FIELDS})
                or identifier != row['id']
                or any(not isinstance(row[key], str) or not re.fullmatch(r'[0-9a-f]{64}', row[key])
                       for key in ('owner', 'device'))
                or row['status'] not in ('pending', 'canceled', 'acknowledged')):
            raise _unavailable()
    return store['records']


def _save(state, entries, identifier, record):
    previous = state.value.get('aiReviewQueue')
    state.value['aiReviewQueue'] = {'schemaVersion': 1, 'records': {**entries, identifier: record}}
    try:
        state.save()
    except OSError:
        if previous is None:
            state.value.pop('aiReviewQueue')
        else:
            state.value['aiReviewQueue'] = previous
        raise _unavailable() from None


def list_records(state, now):
    owner = _owner(state)
    return [_dto(state, row, now) for row in sorted(_entries(state).values(),
            key=lambda row: (row['dueAt'], row['id'])) if row['owner'] == owner]


def create_record(state, body, now):
    if not _valid_payload(body):
        raise AccountError(400, 'invalid_input', 'Invalid review intent.')
    owner = _owner(state)
    entries = _entries(state)
    old = entries.get(body['id'])
    if old is not None and (old['owner'] != owner or any(old[key] != body[key] for key in FIELDS)):
        raise AccountError(409, 'review_conflict', 'Review identifier is already reserved.')
    device = _device(state, body)
    if old is not None and old['status'] != 'pending':
        return _dto(state, old, now)
    if device is None or old is not None and old['device'] != device:
        raise AccountError(409, 'device_changed', 'Device changed. Refresh and review.')
    if old is not None:
        return _dto(state, old, now)
    if body['dueAt'] > now + MAX_FUTURE_MS:
        raise AccountError(400, 'invalid_input', 'Review time is more than 90 days ahead.')
    if len(entries) >= MAX_RECORDS:
        raise AccountError(409, 'review_limit', 'Review storage is full. Identifiers cannot be reused.')
    record = {**body, 'owner': owner, 'device': device, 'status': 'pending'}
    _save(state, entries, body['id'], record)
    return _dto(state, record, now)


def transition_record(state, identifier, action, now):
    if not _id(identifier) or action not in ('cancel', 'acknowledge'):
        raise AccountError(400, 'invalid_input', 'Invalid review action.')
    owner = _owner(state)
    entries = _entries(state)
    old = entries.get(identifier)
    if old is None or old['owner'] != owner:
        raise AccountError(404, 'not_found', 'Review intent not found.')
    target = 'canceled' if action == 'cancel' else 'acknowledged'
    if old['status'] == target:
        return _dto(state, old, now)
    if old['status'] != 'pending':
        raise AccountError(409, 'review_conflict', 'Review intent is already closed.')
    if action == 'acknowledge' and (_device(state, old) != old['device'] or old['dueAt'] > now):
        raise AccountError(409, 'review_not_due', 'Review intent is not currently due.')
    record = {**old, 'status': target}
    _save(state, entries, identifier, record)
    return _dto(state, record, now)


def _authorize(handler):
    state = handler.server.state
    identifier = state.authenticate(handler.headers.get('Authorization', ''))
    if identifier not in state.value.get('ownerSessions', {}):
        raise AccountError(403, 'owner_required', 'Sign in to the owner account.')
    _owner(state)


def handle_review_queue(handler, path, method):
    # This request-local logger also covers error responses from ApiHandler.
    # Never log caller-controlled targets (including rejected query strings).
    handler.log_request = lambda code='-', size='-': handler.log_message('Private AI review request %s', code)
    state = handler.server.state
    with state.transaction():
        _authorize(handler)
    # BaseHTTPRequestHandler collapses leading slashes in self.path. Compare
    # the original request-target token so normalization cannot create authority.
    if handler.requestline.split()[1] != path:
        raise AccountError(400, 'invalid_input', 'Invalid review request target.')
    match = re.fullmatch(r'/v1/ai-review-queue(?:/([A-Za-z0-9_-]{1,100})/(cancel|acknowledge))?', path)
    if not match:
        raise AccountError(404, 'not_found', 'Review endpoint not found.')
    identifier, action = match.groups()
    if method not in (('POST',) if action else ('GET', 'POST')):
        raise AccountError(405, 'method_not_allowed', 'Method not allowed.')
    lengths = handler.headers.get_all('Content-Length', [])
    if (handler.headers.get('Transfer-Encoding') is not None or len(lengths) > 1
            or method == 'POST' and (len(lengths) != 1 or re.fullmatch(r'[0-9]+', lengths[0]) is None)
            or method == 'GET' and lengths not in ([], ['0'])):
        raise AccountError(400, 'invalid_input', 'Invalid review request framing.')
    # Receive all caller-controlled bytes outside the shared state lock.
    body = handler.read_json(65536) if method == 'POST' else None
    if action and body != {}:
        raise AccountError(400, 'invalid_input', 'The review action takes an empty object.')
    with state.transaction():
        _authorize(handler)
        result = {'schemaVersion': 1, 'controllerId': state.value['controllerId']}
        if action:
            result['record'] = transition_record(state, identifier, action, now_ms())
        elif method == 'POST':
            result['record'] = create_record(state, body, now_ms())
        else:
            result['records'] = list_records(state, now_ms())
    handler.send_json(200, result)
