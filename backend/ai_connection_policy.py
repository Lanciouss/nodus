"""Bounded future-only consent; no collection, execution or network I/O.

Call policy functions inside the caller-owned ``state.transaction()`` after
owner-session authorization, using a current server-created registry binding.
The policy cannot authenticate sessions or discover whether a binding is current
in an external registry. It only checks the controller and owner workspace.

The first public read durably pins OFF/revision 0 to the owner, full binding and
device incarnation (complete device plus monotonic workspace revision). ANY
workspace edit conservatively invalidates consent, including appearance changes;
device ID/revision reuse after deletion cannot resurrect a grant, even unread.
Observed invalidations persist OFF with a newer revision. Without that baseline
an old, never-submitted revision-0 draft could authorize a rebound device.
Unchanged reads do not write. Tombstones are retained rather than evicted because
eviction would make old expected revisions reusable; a full store fails closed.
"""

import hashlib
import json
import re
from contextlib import contextmanager
from types import SimpleNamespace

from owner_accounts import AccountError

MAX_REVISION = 2**53 - 1
MAX_CONNECTIONS = 32
ID_FIELDS = ('id', 'installationId', 'controllerId', 'deviceId')


def _safe_revision(value):
    return type(value) is int and 0 <= value <= MAX_REVISION


def _next_revision(value):
    if value >= MAX_REVISION:
        raise AccountError(409, 'consent_revision_limit', 'Consent revision limit reached.')
    return value + 1


def _valid_binding(binding):
    return (isinstance(binding, dict)
            and set(binding) == {*ID_FIELDS, 'tool', 'deviceRevision'}
            and all(isinstance(binding[key], str)
                    and re.fullmatch(r'[A-Za-z0-9_-]{1,100}', binding[key]) for key in ID_FIELDS)
            and binding['tool'] == 'hermes' and _safe_revision(binding['deviceRevision']))


def _validate_binding(state, binding):
    if not _valid_binding(binding):
        raise AccountError(400, 'invalid_connection', 'Invalid connection binding.')
    owner = state.value.get('owner')
    if (not isinstance(owner, dict)
            or not isinstance(owner.get('username'), str)
            or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}', owner['username'])
            or not isinstance(owner.get('salt'), str)
            or not re.fullmatch(r'[0-9a-f]{32}', owner['salt'])):
        raise AccountError(403, 'owner_required', 'A current owner account is required.')
    workspace = state.value.get('ownerWorkspace')
    configuration = workspace.get('configuration') if isinstance(workspace, dict) else None
    devices = configuration.get('devices') if isinstance(configuration, dict) else None
    matches = [device for device in devices if isinstance(device, dict)
               and device.get('id') == binding['deviceId']] if isinstance(devices, list) else []
    if (not isinstance(workspace, dict) or not _safe_revision(workspace.get('revision'))
            or workspace['revision'] < 1
            or binding['controllerId'] != state.value.get('controllerId') or len(matches) != 1
            or not _safe_revision(matches[0].get('revision'))
            or matches[0]['revision'] != binding['deviceRevision']):
        raise AccountError(409, 'connection_changed', 'Connection changed. Refresh and review before saving.')
    # Device revision one can be reused after deletion. The account API never
    # rewinds workspace revision, even if no inventory read observes the gap.
    # Conservatively invalidate on ANY workspace edit, including appearance.
    return hashlib.sha256(json.dumps(
        [workspace['revision'], matches[0]], sort_keys=True,
        separators=(',', ':')).encode()).hexdigest()


def _entries(state):
    entries = state.value.get('aiConnectionConsent', {})
    if not isinstance(entries, dict) or len(entries) > MAX_CONNECTIONS:
        raise AccountError(503, 'consent_unavailable', 'Stored consent is unavailable.')
    for identifier, entry in entries.items():
        if (not isinstance(entry, dict)
                or set(entry) not in ({'owner', 'binding', 'revision', 'messages', 'images', 'scope'},
                                     {'owner', 'device', 'binding', 'revision', 'messages', 'images', 'scope'})
                or 'device' in entry and (not isinstance(entry['device'], str)
                                         or not re.fullmatch(r'[0-9a-f]{64}', entry['device']))
                or not _valid_binding(entry['binding']) or identifier != entry['binding']['id']
                or not isinstance(entry['owner'], str) or not re.fullmatch(r'[0-9a-f]{64}', entry['owner'])
                or not _safe_revision(entry['revision']) or type(entry['messages']) is not bool
                or type(entry['images']) is not bool or entry['images'] and not entry['messages']
                or entry['scope'] != 'future-only'):
            raise AccountError(503, 'consent_unavailable', 'Stored consent is unavailable.')
    return entries


def _current(state, binding, device):
    entries = _entries(state)
    if binding['id'] not in entries and len(entries) >= MAX_CONNECTIONS:
        raise AccountError(409, 'consent_limit', 'Consent storage is full. Review registered connections.')
    owner = state.value['owner']
    # Account recovery rotates salt. Never retain the password digest or raw salt.
    identity = hashlib.sha256(json.dumps(
        [state.value['controllerId'], owner['username'], owner['salt']],
        separators=(',', ':')).encode()).hexdigest()
    old = entries.get(binding['id'])
    if (old is not None and old['owner'] == identity and old['binding'] == binding
            and old.get('device') == device):
        return old
    # Legacy entries without an incarnation are also invalidated, never reset
    # to revision zero or trusted as grants to the current device.
    return {'owner': identity, 'device': device, 'binding': dict(binding),
            'revision': _next_revision(old['revision']) if old is not None else 0,
            'messages': False, 'images': False, 'scope': 'future-only'}


def _dto(binding, capabilities, consent):
    if not isinstance(capabilities, dict):
        raise AccountError(503, 'capability_unavailable', 'Connection capabilities are unavailable.')
    return {
        **{key: binding[key] for key in ('id', 'installationId', 'controllerId', 'deviceId', 'tool')},
        'capabilities': {'messages': capabilities.get('messages') is True,
                         'images': capabilities.get('images') is True,
                         'reply': False, 'approve': False},
        'consent': {key: consent[key] for key in ('revision', 'messages', 'images', 'scope')},
        'captureActive': False,
    }


def _save_entries(state, entries):
    previous = state.value.get('aiConnectionConsent')
    state.value['aiConnectionConsent'] = entries
    try:
        state.save()
    except OSError:
        if previous is None:
            state.value.pop('aiConnectionConsent')
        else:
            state.value['aiConnectionConsent'] = previous
        raise AccountError(503, 'consent_unavailable', 'Consent could not be saved. Try again.') from None


def _save_entry(state, identifier, entry):
    _save_entries(state, {**state.value.get('aiConnectionConsent', {}), identifier: entry})


@contextmanager
def staged_consent(state):
    """Commit an entire consent response once, under the caller's state lock.

    Policy operations replace consent dictionaries rather than mutating existing
    entries. Their saves here touch only this copy-on-write view. Validation or
    projection errors discard it; a failed durable save restores original memory.
    Use this view only for the consent policy, never other ApiState operations.
    """
    staged = SimpleNamespace(value=dict(state.value), save=lambda: None)
    yield staged
    entries = staged.value.get('aiConnectionConsent')
    if entries != state.value.get('aiConnectionConsent'):
        _save_entries(state, entries)


def public_connection(state, binding, capabilities):
    """Return a detached DTO, pinning first observation or invalidating a rebind.

    May save one OFF entry, only after all validation. Raises AccountError on
    invalid bindings, unavailable storage/capabilities, or failed durable saves.
    """
    device = _validate_binding(state, binding)
    current = _current(state, binding, device)
    result = _dto(binding, capabilities, current)
    old = state.value.get('aiConnectionConsent', {}).get(binding['id'])
    if old != current:
        _save_entry(state, binding['id'], current)
    return result


def update_consent(state, binding, capabilities, body):
    """Validate an exact future-only CAS request, save one entry and return its DTO.

    The request must name the current installation and observed consent revision.
    Every accepted update advances the revision, including a repeated OFF choice.
    An invalid request never initializes, resets or otherwise writes consent.
    """
    device = _validate_binding(state, binding)
    if (not isinstance(body, dict)
            or set(body) != {'expectedRevision', 'installationId', 'messages', 'images', 'scope'}
            or not _safe_revision(body['expectedRevision'])
            or not isinstance(body['installationId'], str)
            or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', body['installationId'])
            or type(body['messages']) is not bool or type(body['images']) is not bool
            or body['scope'] != 'future-only' or body['images'] and not body['messages']):
        raise AccountError(400, 'invalid_input', 'Invalid consent request.')
    if body['installationId'] != binding['installationId']:
        raise AccountError(409, 'connection_changed', 'Connection changed. Refresh and review before saving.')
    consent = _current(state, binding, device)
    current = _dto(binding, capabilities, consent)
    if any(body[key] and not current['capabilities'][key] for key in ('messages', 'images')):
        # Capability freshness is a conflict, not a loss of owner authority.
        raise AccountError(409, 'capability_unavailable', 'This read capability is unavailable.')
    if body['expectedRevision'] != current['consent']['revision']:
        raise AccountError(409, 'consent_conflict', 'Consent changed. Refresh and review before saving.')
    changed = {
        'owner': consent['owner'], 'device': consent['device'], 'binding': dict(binding),
        'revision': _next_revision(current['consent']['revision']),
        'messages': body['messages'], 'images': body['images'], 'scope': body['scope'],
    }
    _save_entry(state, binding['id'], changed)
    return _dto(binding, capabilities, changed)
