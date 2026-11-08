#!/usr/bin/env python3
"""Optional Agent Hub file staging, deliberately separate from release/install.py."""

import hashlib
import argparse
import errno
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path, PurePosixPath
import re
import secrets
import stat
import subprocess

BASELINE_API = '3d03aadb98258d2ee623a2061f1102d698c819bbbe578a5e91ee93dd27a78041'
API = 'usr/local/lib/power-control-api/api.py'
READER = 'usr/local/lib/power-control-api/agent_hub.py'
HOME = 'opt/nodus-agent-hub'
UNIT = 'etc/systemd/system/nodus-agent-hub-worker.service'
BACKUP = 'var/lib/nodus-agent-hub-install'
STATE = BACKUP + '/installation.json'
PAYLOADS = {'install.py', 'controller/api.py', 'controller/agent_hub.py', 'worker/agent_hub.py',
            'worker/agent_hub_worker.py', 'worker/herdr_readonly.py', 'nodus-agent-hub-worker.service'}
WORKER = 'nodus-agent-hub-worker.service'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2) + '\n').encode()


def decode(raw):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            if key in value: raise Refused('Duplicate lifecycle metadata field.')
            value[key] = item
        return value
    def constant(_):
        raise Refused('Nonfinite lifecycle metadata.')
    return json.loads(raw, object_pairs_hook=unique, parse_constant=constant)


NOTICE = ('API activation is not automated. Configuration is preserved and cached by the API; '
          'no route-disabled claim is made without a separately approved API restart. '
          'No Herdr, gateway or power-bridge service action is permitted.')


class Refused(ValueError):
    """The requested operation is not safe under the bounded lifecycle contract."""


class FixtureRunner:
    """Non-executing runner for disposable tests; never invokes a subprocess."""
    def __init__(self):
        self.actions = []

    def require_offline(self):
        pass

    def stop_worker(self):
        self.actions.append(('stop', WORKER))


class SystemRunner:
    @staticmethod
    def require_offline():
        for name in ('power-control-api.service', WORKER):
            result = subprocess.run(['systemctl', 'is-active', name], capture_output=True, timeout=5)
            if result.returncode not in (3, 4) or name == 'power-control-api.service' and result.returncode != 3:
                raise Refused('Stop the API and optional worker in an approved maintenance window before staging or restoring code. No service was stopped.')

    @staticmethod
    def stop_worker():
        subprocess.run(['systemctl', 'stop', WORKER], check=True, timeout=15,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def relative_parts(value):
    parts = PurePosixPath(value).parts
    if not parts or value != str(PurePosixPath(value)) or PurePosixPath(value).is_absolute() or '..' in parts or '\\' in value:
        raise Refused('Unsafe relative staging path.')
    return parts


def read_fd(fd, owners, limit):
    before = os.fstat(fd)
    if not stat.S_ISREG(before.st_mode) or before.st_uid not in owners or before.st_nlink != 1 or before.st_mode & 0o6022 or before.st_size > limit:
        raise Refused('Unsafe staged file type, owner, permissions or size.')
    raw = b''
    while len(raw) <= limit:
        chunk = os.read(fd, min(8192, limit + 1 - len(raw)))
        if not chunk: break
        raw += chunk
    after = os.fstat(fd)
    if len(raw) != before.st_size or (before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns):
        raise Refused('Staged file changed during verification.')
    return raw


def open_directory(path, owners):
    path = Path(path).absolute()
    fd = os.open('/', os.O_RDONLY | os.O_DIRECTORY)
    private = False
    try:
        for part in path.parts[1:]:
            if part in ('', '.', '..'): raise Refused('Unsafe directory path.')
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd); fd = child
            info = os.fstat(fd)
            if info.st_uid not in owners or info.st_mode & 0o022 and not private:
                raise Refused('Unsafe staging directory ownership or permissions.')
            private |= stat.S_IMODE(info.st_mode) == 0o700
        return fd
    except BaseException:
        os.close(fd)
        raise


def bundle_payload(bundle, pin):
    if type(pin) is not str or not re.fullmatch('[a-f0-9]{64}', pin):
        raise Refused('Supply the independently verified manifest SHA-256.')
    owners = {0, os.getuid(), int(os.environ.get('SUDO_UID', os.getuid()))}
    root = open_directory(bundle, owners)
    def read(name, limit=1024 * 1024):
        fd = os.dup(root)
        try:
            parts = relative_parts(name)
            for part in parts[:-1]:
                child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
                os.close(fd); fd = child
                info = os.fstat(fd)
                if info.st_uid not in owners or info.st_mode & 0o022:
                    raise Refused('Unsafe bundle subdirectory.')
            file = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
            try: return read_fd(file, owners, limit)
            finally: os.close(file)
        finally: os.close(fd)
    try:
        raw = read('manifest.json', 8192)
        if sha(raw) != pin: raise Refused('Manifest checksum mismatch.')
        manifest = decode(raw)
        if type(manifest) is not dict or set(manifest) != {'format', 'version', 'baselineApiSha256', 'files'} or type(manifest['format']) is not int or manifest['format'] != 1 or manifest['baselineApiSha256'] != BASELINE_API:
            raise Refused('Unsupported bundle format or original API.')
        if type(manifest['version']) is not str or not re.fullmatch('[A-Za-z0-9][A-Za-z0-9_-]{0,63}', manifest['version']) or manifest['version'].lower() == 'current' or type(manifest['files']) is not dict or set(manifest['files']) != PAYLOADS:
            raise Refused('Unsupported version or bundle file list.')
        payload = {name: read(name) for name in PAYLOADS}
        if any(sha(data) != manifest['files'][name] for name, data in payload.items()):
            raise Refused('Bundle payload checksum mismatch.')
        for name, data in payload.items():
            if name.endswith('.py'): compile(data, name, 'exec')
        return manifest, payload
    finally:
        os.close(root)


class Lifecycle:
    def __init__(self, root, bundle, manifest_sha256, *, fixture=False, runner=None):
        self.root = Path(root).absolute()
        self.bundle = Path(bundle).absolute()
        self.pin = manifest_sha256
        self.fixture = fixture
        self.runner = runner
        self.fd = None
        self.uid = os.geteuid()

    @contextmanager
    def parent(self, relative, create=False):
        parts = relative_parts(relative)
        fd = os.dup(self.fd)
        try:
            for index, part in enumerate(parts[:-1]):
                private = '/'.join(parts[:index + 1]) == BACKUP
                try:
                    child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
                except FileNotFoundError:
                    if not create: raise
                    os.mkdir(part, 0o700 if private else 0o755, dir_fd=fd)
                    child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
                    os.fchmod(child, 0o700 if private else 0o755)
                os.close(fd); fd = child
                info = os.fstat(fd)
                if info.st_uid != self.uid or info.st_mode & 0o022 or private and stat.S_IMODE(info.st_mode) != 0o700:
                    raise Refused('Unsafe destination directory.')
            yield fd, parts[-1]
        finally: os.close(fd)

    def read(self, relative):
        try:
            with self.parent(relative) as (directory, name):
                file = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
                try: return read_fd(file, {self.uid}, 1024 * 1024)
                finally: os.close(file)
        except FileNotFoundError:
            return None

    def write(self, relative, data, mode=0o644):
        self.read(relative)  # Reject symlinks, hardlinks and foreign files before replacement.
        with self.parent(relative, create=True) as (directory, name):
            temporary = '.hub-stage-' + secrets.token_hex(12)
            fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory)
            try:
                with os.fdopen(fd, 'wb') as output:
                    output.write(data); output.flush(); os.fsync(output.fileno()); os.fchmod(output.fileno(), mode)
                os.replace(temporary, name, src_dir_fd=directory, dst_dir_fd=directory)
                os.fsync(directory)
            finally:
                try: os.unlink(temporary, dir_fd=directory)
                except FileNotFoundError: pass

    def remove(self, relative):
        if self.read(relative) is not None:
            with self.parent(relative) as (directory, name):
                os.unlink(name, dir_fd=directory); os.fsync(directory)

    def restore(self, state, targets):
        original = self.read(BACKUP + '/original-api.py')
        if original is None or sha(original) != BASELINE_API:
            raise Refused('Original API backup is missing or changed.')
        for path, expected in state['files'].items():
            data = self.read(path)
            if data is not None and sha(data) not in ({expected, BASELINE_API} if path == API else {expected}):
                raise Refused('Installed code changed outside this staging tool; refusing to overwrite it.')
        self.write(API, original)
        for path in targets:
            if path != API: self.remove(path)
        self.write(STATE, encoded(state | {'phase': 'rolled-back'}), 0o600)

    def run(self, action='plan', *, apply=False):
        if action not in ('plan', 'check', 'install', 'disable', 'repair', 'rollback', 'uninstall'):
            raise Refused('Unsupported lifecycle action.')
        try:
            manifest, payload = bundle_payload(self.bundle, self.pin)
            self.fd = open_directory(self.root, {0, self.uid})
            if self.fixture:
                if self.root == Path('/') or self.read('.nodus-agent-hub-fixture') != b'disposable-only\n':
                    raise Refused('Fixture mode requires an explicitly marked disposable root.')
                runner = self.runner if isinstance(self.runner, FixtureRunner) else FixtureRunner()
            else:
                if self.root != Path('/') or apply and self.uid != 0:
                    raise Refused('Real staging requires the system root and local sudo for --apply.')
                runner = SystemRunner()
            version = manifest['version']
            unit = payload['nodus-agent-hub-worker.service']
            if unit.count(b'/opt/nodus-agent-hub/current/') != 1:
                raise Refused('Unexpected worker unit template.')
            targets = {API: payload['controller/api.py'], READER: payload['controller/agent_hub.py'],
                UNIT: unit.replace(b'/opt/nodus-agent-hub/current/', ('/opt/nodus-agent-hub/' + version + '/').encode()),
                HOME + '/current': (version + '\n').encode()}
            targets.update({HOME + '/' + version + '/' + name.split('/')[1]: data for name, data in payload.items() if name.startswith('worker/')})
            expected = {path: sha(data) for path, data in targets.items()}
            def state_read():
                raw = self.read(STATE)
                state = decode(raw) if raw is not None else None
                if state is not None and (type(state) is not dict or set(state) != {'format', 'version', 'manifestSha256', 'phase', 'files'} or type(state['format']) is not int or state['format'] != 1 or state['version'] != version or state['manifestSha256'] != self.pin or state['files'] != expected or state['phase'] not in ('installing', 'staged', 'rolled-back')):
                    raise Refused('Staging journal belongs to another or malformed bundle.')
                return state
            state = state_read()
            def status():
                if state is None: return 'absent'
                if state['phase'] != 'staged': return state['phase']
                return 'staged' if all((data := self.read(path)) is not None and sha(data) == checksum for path, checksum in expected.items()) else 'damaged'
            report = {'action': action, 'applied': False, 'notice': NOTICE, 'status': status()}
            if not apply or action in ('plan', 'check'): return report
            api = self.read(API)
            missing_recovery = False
            if api is None and state is not None and state['phase'] in ('installing', 'staged') and action in ('repair', 'rollback', 'uninstall'):
                original = self.read(BACKUP + '/original-api.py')
                missing_recovery = original is not None and sha(original) == BASELINE_API
            if action != 'disable' and not missing_recovery and (api is None or sha(api) not in {BASELINE_API, expected[API]}):
                raise Refused('Installed API is not the reviewed original or this exact candidate.')
            if state is None or state['phase'] == 'rolled-back':
                if action not in ('install', 'repair'): return report
                if sha(api) != BASELINE_API or any(self.read(path) is not None for path in targets if path != API):
                    raise Refused('Candidate destination conflicts with existing files.')
            elif action == 'install':
                if report['status'] == 'staged': return report
                raise Refused('Staging is incomplete; use reviewed repair or rollback.')
            if action == 'disable':
                if self.read(UNIT) != targets[UNIT]: raise Refused('Optional worker unit does not match this candidate.')
            else:
                runner.require_offline()
            with self.parent(BACKUP + '/.lock', create=True) as (directory, name):
                fd = os.open(name, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600, dir_fd=directory)
                try:
                    read_fd(fd, {self.uid}, 0)
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    if state_read() != state: raise Refused('Staging changed while waiting for its lock.')
                    if action == 'disable':
                        runner.stop_worker()
                        return report | {'applied': True, 'workerStopped': True}
                    record = {'format': 1, 'version': version, 'manifestSha256': self.pin, 'phase': 'installing', 'files': expected}
                    if action in ('rollback', 'uninstall'):
                        self.restore(state, targets)
                    else:
                        previous = self.read(BACKUP + '/original-api.py')
                        if previous is None: self.write(BACKUP + '/original-api.py', api, 0o600)
                        elif sha(previous) != BASELINE_API: raise Refused('Original API backup changed.')
                        # Refuse foreign edits rather than treating repair as permission to clobber.
                        for path, checksum in expected.items():
                            data = self.read(path)
                            if data is not None and sha(data) not in ({checksum, BASELINE_API} if path == API else {checksum}):
                                raise Refused('A staged file has unrecognized changes; review before repair.')
                        try:
                            self.write(STATE, encoded(record), 0o600)
                            for path, data in targets.items():
                                if path != API: self.write(path, data)
                            self.write(API, targets[API])  # Original backup and complete worker code precede API replacement.
                            self.write(STATE, encoded(record | {'phase': 'staged'}), 0o600)
                        except BaseException:
                            self.restore(record, targets)
                            raise
                    return report | {'applied': True, 'status': 'rolled-back' if action in ('rollback', 'uninstall') else 'staged'}
                finally: os.close(fd)
        except (OSError, ValueError) as error:
            if isinstance(error, Refused): raise
            if isinstance(error, OSError) and error.errno in (errno.ELOOP, errno.ENOTDIR):
                raise Refused('Symlink or invalid path component refused.') from None
            if isinstance(error, OSError): raise
            raise Refused('Malformed lifecycle metadata.') from None
        finally:
            if self.fd is not None: os.close(self.fd); self.fd = None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('plan', 'check', 'install', 'repair', 'disable', 'rollback', 'uninstall'), nargs='?', default='plan')
    parser.add_argument('--bundle', type=Path, required=True)
    parser.add_argument('--manifest-sha256', required=True)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    try:
        report = Lifecycle(Path('/'), args.bundle, args.manifest_sha256).run(args.action, apply=args.apply)
    except (OSError, ValueError, subprocess.SubprocessError):
        parser.exit(1, 'Staging refused or incomplete. Verify the pinned bundle, protected paths, journal and approved maintenance state.\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
