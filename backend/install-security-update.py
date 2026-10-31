#!/usr/bin/env python3
"""Install the reviewed API update without changing routing or controller state."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile
import time
from urllib.request import urlopen


FILES = {"api.py", "http_security.py"}
API_ROOT = Path("/usr/local/lib/power-control-api")
BACKUP_ROOT = Path("/var/backups")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_regular(path, owners):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as handle:
        before = os.fstat(handle.fileno())
        if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_uid not in owners
                or before.st_mode & 0o022 or before.st_size > 1024 * 1024):
            raise RuntimeError("Review file ownership, permissions and type: " + str(path))
        data = handle.read(1024 * 1024 + 1)
        after = os.fstat(handle.fileno())
        if len(data) != before.st_size or (before.st_ino, before.st_size, before.st_mtime_ns) != (after.st_ino, after.st_size, after.st_mtime_ns):
            raise RuntimeError("Release file changed while being checked.")
    return data


def verify_stage(stage, owners):
    info = stage.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid not in owners or info.st_mode & 0o022:
        raise RuntimeError("Use a release directory owned only by you or root, without group/world write access.")
    manifest = json.loads(read_regular(stage / "security-manifest.json", owners))
    if (not isinstance(manifest, dict) or set(manifest) != {"expected_current_api", "files"}
            or not isinstance(manifest["files"], dict) or set(manifest["files"]) != FILES
            or not isinstance(manifest["expected_current_api"], str)
            or not re.fullmatch("[a-f0-9]{64}", manifest["expected_current_api"])):
        raise RuntimeError("Invalid security release manifest.")
    payload = {}
    for name in FILES:
        data = read_regular(stage / name, owners)
        if digest(data) != manifest["files"][name]:
            raise RuntimeError("Release checksum does not match: " + name)
        compile(data, name, "exec")
        payload[name] = data
    if b"from owner_accounts import" in payload["api.py"]:
        raise RuntimeError("This API needs the controller release installer, which includes its account module. No files were changed.")
    return manifest, payload


def atomic_install(path, data):
    fd, temporary = tempfile.mkstemp(prefix=".security-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
            os.fchmod(handle.fileno(), 0o644)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def trusted_directory(path):
    for parent in [path, *path.parents]:
        info = parent.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
            raise RuntimeError("Review the API installation directory ownership: " + str(parent))


def healthy():
    try:
        with urlopen("http://127.0.0.1:8766/v1/health", timeout=1) as response:
            if json.loads(response.read(4096)).get("apiVersion") != 1 or response.headers.get("X-Frame-Options") != "DENY":
                return False
        with urlopen("http://127.0.0.1:8766/", timeout=1) as response:
            return response.status == 200 and response.headers.get("X-Frame-Options") == "DENY"
    except (OSError, ValueError):
        return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Check release and installed source without making changes")
    args = parser.parse_args()
    stage = Path(__file__).absolute().parent
    owners = {0, int(os.environ.get("SUDO_UID", os.getuid()))}
    manifest, payload = verify_stage(stage, owners)
    target = API_ROOT
    trusted_directory(target)
    current = read_regular(target / "api.py", {0})
    if digest(current) not in {manifest["expected_current_api"], manifest["files"]["api.py"]}:
        raise RuntimeError("Installed API differs from the audited version. Audit it before replacing it.")
    if args.check:
        print("Release checks passed. No files, services or routes were changed.")
        return
    if os.geteuid() != 0:
        raise RuntimeError("Run with sudo python3 -I ./install-security-update.py")
    lock = os.open(target / ".security-update.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        # Recheck after taking the upgrade lock; another installer may have finished.
        current = read_regular(target / "api.py", {0})
        if digest(current) not in {manifest["expected_current_api"], manifest["files"]["api.py"]}:
            raise RuntimeError("Installed API changed. Stop and review it.")
        helper = target / "http_security.py"
        previous_helper = read_regular(helper, {0}) if helper.exists() or helper.is_symlink() else None
        if current == payload["api.py"] and previous_helper == payload["http_security.py"] and healthy():
            print("This security update is already installed and healthy.")
            return
        trusted_directory(BACKUP_ROOT)
        backup = Path(tempfile.mkdtemp(prefix="power-control-security-", dir=BACKUP_ROOT))
        (backup / "api.py").write_bytes(current)
        if previous_helper is not None:
            (backup / "http_security.py").write_bytes(previous_helper)
        print("Backup:", backup)
        print("Restarting the API will briefly interrupt connections. Pairings, schedules and routes are preserved.")
        try:
            atomic_install(helper, payload["http_security.py"])
            atomic_install(target / "api.py", payload["api.py"])
            subprocess.run(["systemctl", "restart", "power-control-api.service"], check=True)
            for _ in range(15):
                if healthy():
                    print("Security update installed; API and app are healthy. Tailscale routing was not changed.")
                    return
                time.sleep(.5)
            raise RuntimeError("Updated API/app did not pass health checks.")
        except Exception:
            atomic_install(target / "api.py", current)
            if previous_helper is None:
                helper.unlink(missing_ok=True)
            else:
                atomic_install(helper, previous_helper)
            subprocess.run(["systemctl", "restart", "power-control-api.service"], check=False)
            print("Previous API source restored. Review service logs before retrying.")
            raise
    finally:
        os.close(lock)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, SyntaxError) as error:
        raise SystemExit(str(error))
