#!/usr/bin/env python3
"""Verified upgrade for an existing Power Control v4 controller and terminal gateway."""
import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import tempfile
import time
from urllib.request import urlopen

TARGETS = {
    'api.py': Path('/usr/local/lib/power-control-api/api.py'),
    'owner_accounts.py': Path('/usr/local/lib/power-control-api/owner_accounts.py'),
    'http_security.py': Path('/usr/local/lib/power-control-api/http_security.py'),
    'legacy_v4.py': Path('/usr/local/lib/power-control-api/legacy_v4.py'),
    'terminal_gateway.py': Path('/usr/local/lib/power-control-terminal/terminal_gateway.py'),
}
LEGACY_TARGETS = frozenset(TARGETS)
# API imports only; the optional collector has a separate unprivileged installer.
NEW_MODULES = frozenset({
    'agent_hub.py', 'ai_connection_policy.py', 'ai_connection_service.py',
    'ai_connections_http.py', 'hermes_gateway_probe.py', 'ai_review_queue.py',
})
TARGETS.update({name: TARGETS['api.py'].parent / name for name in sorted(NEW_MODULES)})
OPTIONAL_PREVIOUS = NEW_MODULES | {'owner_accounts.py'}
DROPIN = Path('/etc/systemd/system/power-control-api.service.d/30-nodus-release.conf')
RELEASES = Path('/usr/local/share/nodus/releases')
BACKUPS = Path('/var/backups')
SERVICES = ['power-control-api.service', 'power-control-terminal.service']
VERSION = re.compile(r'\d+\.\d+\.\d+(?:-[a-z0-9.-]+)?')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_file(path, owners, limit=32 * 1024 * 1024):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    with os.fdopen(fd, 'rb') as handle:
        before = os.fstat(handle.fileno())
        if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_uid not in owners
                or before.st_mode & 0o022 or before.st_size > limit):
            raise ValueError('Unsafe file ownership, permissions, type, or size: ' + str(path))
        data = handle.read(limit + 1)
        after = os.fstat(handle.fileno())
        if len(data) != before.st_size or (before.st_ino, before.st_size, before.st_mtime_ns) != (after.st_ino, after.st_size, after.st_mtime_ns):
            raise ValueError('File changed during verification: ' + str(path))
        return data


def directory(path, owners):
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid not in owners or info.st_mode & 0o022:
        raise ValueError('Unsafe directory ownership or permissions: ' + str(path))


def verify(stage, owners):
    directory(stage, owners)
    manifest = json.loads(read_file(stage / 'release.json', owners))
    if not isinstance(manifest, dict):
        raise ValueError('Invalid release manifest')
    backend_only = manifest.get('mode') == 'backend-only'
    keys = {'version', 'files', 'supportedInstalled'} | ({'mode'} if backend_only else set())
    if set(manifest) != keys or not isinstance(manifest['version'], str) or not VERSION.fullmatch(manifest['version']):
        raise ValueError('Invalid release manifest')
    if not isinstance(manifest['files'], dict) or not 7 <= len(manifest['files']) <= 600:
        raise ValueError('Invalid release file list')
    histories = manifest['supportedInstalled']
    if not isinstance(histories, dict) or any(
            not isinstance(values, list) or any(not isinstance(value, str) or not re.fullmatch(r'[0-9a-f]{64}', value) for value in values)
            for values in histories.values()):
        raise ValueError('Invalid supported installation history')
    modules = set(histories)
    allowed_sets = (set(TARGETS),) if backend_only else (set(TARGETS), LEGACY_TARGETS)
    if modules not in allowed_sets:
        raise ValueError('Invalid supported installation list')
    required = set(modules)
    if not backend_only:
        required |= {'dist/index.html', 'dist/manifest.json', 'dist/release.json'}
    elif set(manifest['files']) != required:
        raise ValueError('Backend-only payload must contain exactly the runtime modules')
    if not required <= manifest['files'].keys():
        raise ValueError('Release payload is incomplete')
    payload = {}
    total = 0
    for name, expected in manifest['files'].items():
        parts = PurePosixPath(name).parts
        if (not parts or name != str(PurePosixPath(name)) or PurePosixPath(name).is_absolute()
                or '..' in parts or '\\' in name or not (name in modules or (not backend_only and name.startswith('dist/')))):
            raise ValueError('Invalid release path: ' + name)
        parent = stage
        for part in parts[:-1]:
            parent = parent / part
            directory(parent, owners)
        data = read_file(stage / name, owners)
        total += len(data)
        if total > 100 * 1024 * 1024 or sha(data) != expected:
            raise ValueError('Release checksum or size mismatch: ' + name)
        if name in TARGETS:
            compile(data, name, 'exec')
        payload[name] = data
    return manifest, payload


def atomic(path, data):
    fd, temporary = tempfile.mkstemp(prefix='.nodus-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
            os.fchmod(handle.fileno(), 0o644)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def systemctl(*args):
    subprocess.run(['systemctl', *args], check=True)


def health(version, *, backend_only=False):
    try:
        for port in [8766, 8767]:
            with urlopen(f'http://127.0.0.1:{port}/v1/health', timeout=2) as response:
                if json.loads(response.read(4096)).get('apiVersion') != 1:
                    return False
            if not backend_only:
                with urlopen(f'http://127.0.0.1:{port}/release.json', timeout=2) as response:
                    if json.loads(response.read(4096)).get('version') != version:
                        return False
        return True
    except (OSError, ValueError):
        return False


def preflight(manifest):
    for name in ['server-power-control', 'power_loader.py', 'laptop_controls.py']:
        read_file(Path('/usr/local/sbin') / name, {0})
    previous = {}
    for name in manifest['supportedInstalled']:
        target = TARGETS[name]
        directory(target.parent, {0})
        try:
            data = read_file(target, {0})
        except FileNotFoundError:
            if name not in OPTIONAL_PREVIOUS:
                raise
            previous[name] = None
            continue
        if sha(data) not in [manifest['files'][name], *manifest['supportedInstalled'][name]]:
            raise ValueError('Installed source is unrecognized. Review before upgrading: ' + str(target))
        previous[name] = data
    if manifest.get('mode') != 'backend-only':
        previous['web-dropin'] = read_file(DROPIN, {0}) if DROPIN.exists() or DROPIN.is_symlink() else None
    status = json.loads(subprocess.check_output(['tailscale', 'serve', 'status', '--json']))
    web = [(host, config) for host, config in status.get('Web', {}).items() if host.endswith(':8444')]
    if len(web) != 1 or web[0][1].get('Handlers', {}).get('/') != {'Proxy': 'http://127.0.0.1:8767'}:
        raise ValueError('Port 8444 must privately proxy the terminal gateway on 127.0.0.1:8767. Routing was not changed.')
    if any(host.endswith((':8443', ':8444')) and enabled for host, enabled in status.get('AllowFunnel', {}).items()):
        raise ValueError('Disable public Funnel on the app/API ports before installing.')
    version = subprocess.check_output(['/opt/power-control-terminal/bin/python', '-I', '-c',
        'import importlib.metadata; print(importlib.metadata.version("aiohttp"))'], text=True).strip()
    if not re.fullmatch(r'3\.\d+\.\d+', version) or tuple(map(int, version.split('.'))) < (3, 14, 1):
        raise ValueError('Update the existing terminal environment to aiohttp >=3.14.1,<4 before upgrading.')
    return previous, 'https://' + web[0][0]


def safe_destination(path, *, deleting=False):
    # Check from / down without resolving symlinks. Root-owned, non-writable
    # ancestors keep an unprivileged user from redirecting the later mutation.
    for parent in reversed(path.parents):
        try:
            directory(parent, {0})
        except FileNotFoundError:
            if deleting:
                return
            raise
    try:
        read_file(path, {0})
    except FileNotFoundError:
        pass


@contextmanager
def upgrade_lock():
    path = TARGETS['api.py'].parent / '.nodus-upgrade.lock'
    safe_destination(path)
    lock = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, 0o600)
    with os.fdopen(lock, 'w') as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def restore(backup):
    """Restore verified files; callers must hold upgrade_lock throughout."""
    if backup.parent != BACKUPS or not backup.name.startswith('nodus-'):
        raise ValueError('Choose the backup directory printed by this installer')
    directory(backup, {0})
    state = json.loads(read_file(backup / 'backup.json', {0}))
    if not isinstance(state, dict):
        raise ValueError('Invalid rollback manifest')
    backend_only = state.get('format') == 2 and state.get('mode') == 'backend-only'
    if backend_only:
        if set(state) != {'format', 'mode', 'files'} or not isinstance(state['files'], dict):
            raise ValueError('Invalid rollback manifest')
        state = state['files']
    # Only the exact historical five-module set is legacy, not arbitrary subsets.
    allowed_sets = (set(TARGETS),) if backend_only else (set(TARGETS) | {'web-dropin'}, LEGACY_TARGETS | {'web-dropin'})
    if set(state) not in allowed_sets:
        raise ValueError('Invalid rollback manifest')
    data = {}
    for name, expected in state.items():
        if expected is None and name in TARGETS and name not in OPTIONAL_PREVIOUS:
            raise ValueError('A required source file is missing from the backup')
        data[name] = read_file(backup / name, {0}) if expected is not None else None
        if data[name] is not None and sha(data[name]) != expected:
            raise ValueError('Backup checksum mismatch')
    # Preflight the complete write/delete set before touching code or sessions.
    for name, contents in data.items():
        target = DROPIN if name == 'web-dropin' else TARGETS[name]
        safe_destination(target, deleting=contents is None)
    if data['owner_accounts.py'] is None and TARGETS['owner_accounts.py'].exists():
        api = TARGETS['api.py']
        directory(api.parent, {0})
        for name in ('api.py', 'http_security.py', 'owner_accounts.py'):
            read_file(TARGETS[name], {0})
        retirement = f"import runpy,sys; sys.path.insert(0,{str(api.parent)!r}); sys.argv=[{str(api)!r},'retire-owner-sessions']; runpy.run_path(sys.argv[0],run_name='__main__')"
        systemctl('stop', *SERVICES)
        subprocess.run(['/usr/bin/python3', '-I', '-c', retirement], check=True)
    for name in TARGETS:
        if name not in state:
            continue
        target = TARGETS[name]
        if data[name] is None:
            target.unlink(missing_ok=True)
        else:
            atomic(target, data[name])
    if not backend_only:
        if data['web-dropin'] is None:
            DROPIN.unlink(missing_ok=True)
        else:
            atomic(DROPIN, data['web-dropin'])
    systemctl('daemon-reload')
    systemctl('restart', *SERVICES)
    print('Previous code and web selection restored. Legacy pairings and schedules were kept; account sessions are revoked when restoring a pre-account release.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--rollback', type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    if args.rollback:
        if os.geteuid() != 0:
            raise ValueError('Run rollback with sudo python3 -I ./install.py --rollback BACKUP')
        with upgrade_lock():
            restore(args.rollback)
        return
    stage = Path(__file__).absolute().parent
    owners = {0, int(os.environ.get('SUDO_UID', os.getuid()))}
    manifest, payload = verify(stage, owners)
    previous, origin = preflight(manifest)
    backend_only = manifest.get('mode') == 'backend-only'
    if args.check:
        print('Release and installed source verified. No changes made. App:', origin)
        return
    if os.geteuid() != 0:
        raise ValueError('Run sudo python3 -I ./install.py; type the password locally, never in chat.')
    directory(BACKUPS, {0})
    with upgrade_lock():
        previous, origin = preflight(manifest)
        destination = RELEASES / manifest['version']
        if not backend_only:
            if destination.exists():
                directory(destination, {0})
                for name, data in payload.items():
                    if name.startswith('dist/') and read_file(destination / name[5:], {0}) != data:
                        raise ValueError('This version already exists with different content; use a new version.')
            else:
                RELEASES.mkdir(parents=True, exist_ok=True, mode=0o755)
                RELEASES.chmod(0o755)
                directory(RELEASES, {0})
                temporary = Path(tempfile.mkdtemp(prefix='.stage-', dir=RELEASES))
                try:
                    for name, data in payload.items():
                        if name.startswith('dist/'):
                            target = temporary / name[5:]
                            target.parent.mkdir(parents=True, exist_ok=True, mode=0o755)
                            for parent in [target.parent, *target.parent.parents]:
                                if parent == RELEASES:
                                    break
                                parent.chmod(0o755)
                            atomic(target, data)
                    temporary.chmod(0o755)
                    temporary.rename(destination)
                finally:
                    if temporary.exists():
                        shutil.rmtree(temporary)
        backup = Path(tempfile.mkdtemp(prefix='nodus-', dir=BACKUPS))
        for name, data in previous.items():
            if data is not None:
                (backup / name).write_bytes(data)
        backup_state = {name: sha(data) if data is not None else None for name, data in previous.items()}
        if backend_only:
            backup_state = {'format': 2, 'mode': 'backend-only', 'files': backup_state}
        (backup / 'backup.json').write_text(json.dumps(backup_state))
        print('Backup:', backup, flush=True)
        print('Installing Nodus ' + manifest['version'] + '. API connections and terminal shells will briefly disconnect.', flush=True)
        try:
            for name in manifest['supportedInstalled']:
                atomic(TARGETS[name], payload[name])
            if not backend_only:
                DROPIN.parent.mkdir(parents=True, exist_ok=True, mode=0o755)
                directory(DROPIN.parent, {0})
                atomic(DROPIN, f'[Service]\nEnvironment=POWER_CONTROL_WEB_ROOT={destination}\n'.encode())
                systemctl('daemon-reload')
            if not backend_only:
                systemctl('enable', *SERVICES)
            systemctl('restart', *SERVICES)
            for _ in range(20):
                healthy = health(manifest['version'], backend_only=True) if backend_only else health(manifest['version'])
                if healthy:
                    print('Installed and healthy:', origin, flush=True)
                    print('Pair a new app: sudo python3 /usr/local/lib/power-control-api/api.py pair')
                    return
                time.sleep(.5)
            raise RuntimeError('New services failed their health checks')
        except Exception:
            restore(backup)
            raise


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        raise SystemExit(str(error))
