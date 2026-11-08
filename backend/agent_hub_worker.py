"""Optional unprivileged metadata collector; never imported by the root API."""
import json
import fcntl
import stat
from contextlib import contextmanager
import os
import secrets
import time
import signal
import sys
import threading
from typing import Any
from herdr_readonly import Projection, ReadOnlyClient, SpikeError
from agent_hub import (MAX_SNAPSHOT, decode, fields, protected_parent, read_protected,
                       require, valid_path, validate_snapshot)


class _SignalStop:
    """Signal-safe flag; only normal execution touches the waiter's lock."""

    def __init__(self):
        self._stopped = False
        self._waiter = threading.Event()

    def set(self):
        # A handler can interrupt Event.wait while its non-reentrant lock is held.
        self._stopped = True

    def is_set(self):
        return self._stopped

    def wait(self, timeout):
        deadline = time.monotonic() + timeout
        while not self._stopped:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            self._waiter.wait(min(0.25, remaining))
        return self._stopped


class Collector:
    def __init__(self, socket_path, snapshot_path):
        self.client = ReadOnlyClient(socket_path)
        self.snapshot_path = snapshot_path
        self.projection = Projection(clock=time.time)
        self.generation = secrets.token_hex(16)
        self.events = []
        self.cursor = 0
        self.connection = 'offline'

    def resnapshot(self, seq, terminals):
        projection = Projection(clock=time.time)
        if not projection.snapshot(seq, terminals):
            raise SpikeError('offline')
        self.projection = projection
        self.generation = secrets.token_hex(16)
        self.events = []
        self.cursor = 0
        self.connection = 'online'

    def connect(self):
        self.close()
        self.client.request('hello')
        initial = self.client.request('events.subscribe')
        self.resnapshot(initial['seq'], initial['terminals'])
        publish(self.snapshot_path, self.snapshot())

    def step(self):
        return self.observe(self.client.read_notification())

    def observe(self, message):
        before = self.projection.view()
        if not self.projection.consume(message):
            after = self.projection.view()
            if after['needs_snapshot']:
                self.connection = 'offline'
                raise SpikeError('offline')
            return False
        if message['method'] == 'missed':
            self.resnapshot(message['params']['seq'], message['params']['terminals'])
            return True
        view = self.projection.view()
        if message['method'] == 'event' and view['events'] and view['events'][-1]['seq'] == message['params']['seq']:
            event = view['events'][-1]
            session = next((s for s in view['sessions'] if s['id'] == event['session_id']), None)
            previous = next((s for s in before['sessions'] if s['id'] == event['session_id']), None)
            if event['type'] == 'status' and (session is None or previous and previous['status'] == session['status']):
                return True
            self.cursor += 1
            self.events.append({'cursor': self.cursor, 'type': event['type'],
                                'sessionId': event['session_id'],
                                'status': session['status'] if session else 'unknown',
                                'observedAt': event['observed_at']})
            self.events = self.events[-32:]
        return True

    def snapshot(self):
        view = self.projection.view()
        return {'schemaVersion': 1, 'generation': self.generation, 'connection': self.connection,
                'publishedAt': time.time(), 'observedAt': view['observed_at'],
                'cursor': self.cursor, 'floor': self.cursor - len(self.events),
                'sessionsTruncated': view['sessions_truncated'], 'eventsTruncated': self.cursor > len(self.events),
                'sessions': [{'id': s['id'], 'label': 'Session', 'lifecycle': s['lifecycle'],
                              'status': s['status'], 'observedAt': s['observed_at']} for s in view['sessions']],
                'events': [dict(e) for e in self.events]}

    def run(self, stop):
        retry_delay = 1
        try:
            while not stop.is_set():
                try:
                    self.connect()
                    connected_at = last_publish = time.monotonic()
                    while self.client.wait_ready(stop):
                        self.step()
                        now = time.monotonic()
                        if now - last_publish >= 1:
                            publish(self.snapshot_path, self.snapshot())
                            last_publish = now
                        if now - connected_at >= 30:
                            retry_delay = 1
                        if stop.wait(0.05):  # Bound processing even under a hostile event flood.
                            break
                except SpikeError as exc:
                    self.connection = str(exc) if str(exc) in ('offline', 'unconfigured', 'incompatible') else 'offline'
                finally:
                    self.close()
                    self.projection.offline()
                    if self.connection == 'online':
                        self.connection = 'offline'
                    publish(self.snapshot_path, self.snapshot())
                if stop.is_set() or stop.wait(retry_delay):
                    break
                retry_delay = min(30, retry_delay * 2)
        finally:
            self.close()

    def close(self):
        self.client.close()


def publish(path, value):
    """Publish complete validated JSON by same-directory atomic replacement."""
    raw = json.dumps(validate_snapshot(value), separators=(',', ':'), allow_nan=False).encode()
    require(len(raw) <= MAX_SNAPSHOT)
    with protected_parent(path, os.geteuid()) as (directory, name):
        temporary = '.snapshot-' + secrets.token_hex(16)
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                     0o600, dir_fd=directory)
        try:
            with os.fdopen(fd, 'wb') as output:
                output.write(raw)
                output.flush()
                os.fsync(output.fileno())
            os.replace(temporary, name, src_dir_fd=directory, dst_dir_fd=directory)
            os.fsync(directory)
        finally:
            try:
                os.unlink(temporary, dir_fd=directory)
            except FileNotFoundError:
                pass


@contextmanager
def worker_lock(path):
    with protected_parent(path + '.lock', os.geteuid()) as (directory, name):
        fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600, dir_fd=directory)
        try:
            info = os.fstat(fd)
            require(stat.S_ISREG(info.st_mode) and stat.S_IMODE(info.st_mode) == 0o600)
            require(info.st_uid == os.geteuid() and info.st_nlink == 1)
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            yield
        finally:
            os.close(fd)


def validate_identity():
    uid, gid = os.geteuid(), os.getegid()
    require(uid > 0 and gid > 0 and os.getuid() == uid and os.getgid() == gid)
    # Refuse supplementary access, including sudo/docker; operator must also audit sudoers/ACLs.
    require(set(os.getgroups()) <= {gid})


def load_worker_config(path):
    value: Any = decode(read_protected(path, os.geteuid(), limit=4096))
    require(type(value) is dict and type(value.get('enabled')) is bool)
    if not value['enabled']:
        fields(value, 'enabled')
        return None
    fields(value, 'enabled socketPath snapshotPath')
    require(valid_path(value['socketPath']) and valid_path(value['snapshotPath']))
    require(value['socketPath'] != value['snapshotPath'] and len(value['socketPath']) <= 100)
    require(path not in (value['socketPath'], value['snapshotPath']))
    with protected_parent(value['snapshotPath'], os.geteuid()):
        pass
    return value


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if not args:
        return 0
    try:
        require(len(args) in (2, 3) and args[0] == '--config')
        require(len(args) == 2 or args[2] == '--check')
        config = load_worker_config(args[1])
        if config is None:
            return 0
        validate_identity()
        if len(args) == 3:
            return 0
        stop = _SignalStop()
        previous = {sig: signal.signal(sig, lambda *_: stop.set()) for sig in (signal.SIGINT, signal.SIGTERM)}
        try:
            with worker_lock(config['snapshotPath']):
                Collector(config['socketPath'], config['snapshotPath']).run(stop)
        finally:
            for sig, handler in previous.items():
                signal.signal(sig, handler)
        return 0
    except (OSError, ValueError, TypeError, RecursionError, SpikeError):
        print('Agent Hub worker unavailable.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
