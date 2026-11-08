"""Root-side Agent Hub file projection. No core transport or process execution."""
import json
import math
import os
import stat
from contextlib import contextmanager
import re
import time
from urllib.parse import parse_qsl
from typing import Any

STATES = ('idle', 'working', 'done', 'blocked', 'error', 'unknown')
CAPABILITIES = dict.fromkeys(('start', 'send', 'stop', 'approve'), False)


MAX_SNAPSHOT = 65536
EVENT_TYPES = ('created', 'restarted', 'status', 'finished', 'lost', 'removed')


def require(condition):
    if not condition:
        raise ValueError('Invalid Agent Hub metadata.')


def fields(value, names):
    require(type(value) is dict and set(value) == set(names.split()))


def integer(value):
    return type(value) is int and 0 <= value < 2**53


def timestamp(value):
    return type(value) in (int, float) and 0 <= value < 2**53 and math.isfinite(value)


def opaque(value, length):
    return type(value) is str and re.fullmatch('[a-f0-9]{' + str(length) + '}', value) is not None


def unique_object(pairs):
    value = {}
    for key, item in pairs:
        require(key not in value)
        value[key] = item
    return value


def decode(raw):
    require(len(raw) <= MAX_SNAPSHOT)
    return json.loads(raw, object_pairs_hook=unique_object,
                      parse_constant=lambda _: require(False))


def validate_snapshot(value):
    fields(value, 'schemaVersion generation connection publishedAt observedAt cursor floor sessionsTruncated eventsTruncated sessions events')
    require(type(value['schemaVersion']) is int and value['schemaVersion'] == 1)
    require(opaque(value['generation'], 32))
    require(value['connection'] in ('online', 'offline', 'incompatible', 'unconfigured'))
    require(timestamp(value['publishedAt']))
    require(value['observedAt'] is None or timestamp(value['observedAt']))
    require(value['connection'] != 'online' or value['observedAt'] is not None)
    require(integer(value['cursor']) and integer(value['floor']) and value['floor'] <= value['cursor'])
    require(type(value['sessionsTruncated']) is bool and type(value['eventsTruncated']) is bool)
    require(type(value['sessions']) is list and len(value['sessions']) <= 64)
    require(type(value['events']) is list and len(value['events']) <= 32)
    identities = set()
    for session in value['sessions']:
        fields(session, 'id label lifecycle status observedAt')
        require(opaque(session['id'], 64) and session['id'] not in identities)
        identities.add(session['id'])
        require(session['label'] == 'Session' and session['lifecycle'] in ('live', 'finished'))
        require(session['status'] in STATES and timestamp(session['observedAt']))
    previous = value['floor']
    for event in value['events']:
        fields(event, 'cursor type sessionId status observedAt')
        require(integer(event['cursor']) and event['cursor'] == previous + 1)
        previous = event['cursor']
        require(event['type'] in EVENT_TYPES and opaque(event['sessionId'], 64))
        require(event['status'] in STATES and timestamp(event['observedAt']))
    require(previous == value['cursor'])
    observations = [item['observedAt'] for item in value['sessions'] + value['events']]
    if value['observedAt'] is not None:
        observations.append(value['observedAt'])
    require(all(observed <= value['publishedAt'] + 5 for observed in observations))
    return value


def empty_snapshot(connection):
    return {'schemaVersion': 1, 'generation': None, 'connection': connection,
            'publishedAt': None, 'observedAt': None, 'cursor': 0, 'floor': 0,
            'sessionsTruncated': False, 'eventsTruncated': False, 'sessions': [], 'events': []}


@contextmanager
def protected_parent(path, uid, private=True):
    """Walk every directory without following symlinks; pin via descriptors."""
    require(type(path) is str and path.startswith('/') and len(path) <= 4096)
    parts = path.split('/')[1:]
    require(bool(parts) and all(p not in ('', '.', '..') for p in parts))
    fd = os.open('/', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        private_ancestor = False
        for part in parts[:-1]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = child
            info = os.fstat(fd)
            require(info.st_uid in (0, uid))
            # A same-owner 0700 ancestor already excludes every other account.
            require(private_ancestor or not info.st_mode & 0o022)
            private_ancestor |= info.st_uid == uid and stat.S_IMODE(info.st_mode) == 0o700
        info = os.fstat(fd)
        require(info.st_uid == uid)
        if private:
            require(stat.S_IMODE(info.st_mode) == 0o700)
        yield fd, parts[-1]
    finally:
        os.close(fd)


def fingerprint(info):
    return (info.st_dev, info.st_ino, info.st_uid, info.st_mode,
            info.st_nlink, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def read_protected(path, uid, limit=MAX_SNAPSHOT, private=True):
    with protected_parent(path, uid, private) as (directory, name):
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        try:
            before = os.fstat(fd)
            require(stat.S_ISREG(before.st_mode) and before.st_uid == uid and before.st_nlink == 1)
            require(stat.S_IMODE(before.st_mode) == 0o600 and before.st_size <= limit)
            raw = b''
            while len(raw) <= limit:
                chunk = os.read(fd, min(8192, limit + 1 - len(raw)))
                if not chunk:
                    break
                raw += chunk
            require(len(raw) <= limit and len(raw) == before.st_size)
            require(fingerprint(before) == fingerprint(os.fstat(fd)))
            require(fingerprint(before) == fingerprint(os.stat(name, dir_fd=directory, follow_symlinks=False)))
            return raw
        finally:
            os.close(fd)


def valid_path(path):
    return (type(path) is str and path.startswith('/') and len(path) <= 4096 and
            all(part not in ('', '.', '..') for part in path.split('/')[1:]) and '\x00' not in path)


def load_api_config(path, owner_uid=0):
    if path is None:
        return SnapshotReader(None, 0)
    try:
        value: Any = decode(read_protected(path, owner_uid, limit=4096))
        require(type(value) is dict and type(value.get('enabled')) is bool)
        if value['enabled'] is False:
            fields(value, 'enabled')
            return SnapshotReader(None, 0)
        fields(value, 'enabled snapshotPath workerUid hostLabel')
        require(valid_path(value['snapshotPath']))
        require(type(value['workerUid']) is int and 0 < value['workerUid'] < 2**31)
        require(type(value['hostLabel']) is str and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9 -]{0,31}', value['hostLabel']) is not None)
        return SnapshotReader(value['snapshotPath'], value['workerUid'], value['hostLabel'])
    except (OSError, ValueError, TypeError, RecursionError):
        return SnapshotReader('', 0)


class SnapshotReader:
    def __init__(self, path, worker_uid, host_label='Agent host'):
        self.path, self.worker_uid, self.host_label = path, worker_uid, host_label

    def read(self):
        if self.path is None:
            return empty_snapshot('disabled')
        try:
            value = validate_snapshot(decode(read_protected(self.path, self.worker_uid)))
            require(value['publishedAt'] <= time.time() + 5)
            return value
        except FileNotFoundError:
            return empty_snapshot('offline')
        except (OSError, ValueError, TypeError, RecursionError):
            return empty_snapshot('unconfigured')

    def response(self, events=False, query=''):
        return self.project_response(self.prepare_response(events, query), events)

    def prepare_response(self, events=False, query=''):
        """Parse the query and read once, outside the controller state lock."""
        require(len(query) <= 160)
        pairs = parse_qsl(query, keep_blank_values=True, strict_parsing=True, max_num_fields=2)
        generation, cursor = None, None
        if pairs:
            require(events and len(pairs) == 2)
            params = dict(pairs)
            fields(params, 'generation cursor')
            generation, number = params['generation'], params['cursor']
            require(opaque(generation, 32) and re.fullmatch(r'0|[1-9][0-9]{0,15}', number) is not None)
            cursor = int(number)
            require(integer(cursor))
        return self.read(), generation, cursor

    def project_response(self, prepared, events=False):
        """Project captured metadata with current freshness; no filesystem I/O."""
        value, generation, cursor = prepared
        view = self.view(value)
        if not events:
            return view
        reset = (generation is None or generation != value['generation'] or
                 cursor < value['floor'] or cursor > value['cursor'])
        return {key: view[key] for key in ('schemaVersion', 'generation', 'connection', 'stale', 'cursor', 'floor', 'eventsTruncated')} | {
            'reset': reset, 'events': [event for event in value['events'] if reset or event['cursor'] > cursor]}

    def view(self, value=None):
        value = self.read() if value is None else value
        now = time.time()
        stale = (value['publishedAt'] is None or value['observedAt'] is None or
                 now - value['publishedAt'] > 30 or now - value['observedAt'] > 45)
        connection = 'stale' if stale and value['connection'] == 'online' else value['connection']
        counts = dict.fromkeys(('total', 'live', 'finished') + STATES, 0)
        for session in value['sessions']:
            counts['total'] += 1
            counts[session['lifecycle']] += 1
            counts[session['status']] += 1
        return {key: item for key, item in value.items() if key != 'events'} | {
            'counts': counts, 'hostLabel': self.host_label, 'stale': stale, 'connection': connection,
            'capabilities': dict(CAPABILITIES)}
