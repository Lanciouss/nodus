#!/usr/bin/env python3
"""Enable the controller's own terminal for the normal sudo user."""
import json
import os
from pathlib import Path
import pwd
import subprocess
import sys


def main():
    if os.geteuid() != 0:
        sys.exit('Run with sudo from your normal account.')
    username = os.environ.get('SUDO_USER', '')
    if not username or username == 'root':
        sys.exit('Run sudo from the normal account you want the terminal to use.')
    user = pwd.getpwnam(username)
    service = pwd.getpwnam('power-terminal')
    config_path = Path('/etc/power-control-terminal.json')
    ssh_path = Path('/etc/power-control-terminal/ssh_config')
    if config_path.exists() or ssh_path.exists():
        sys.exit('Terminal configuration already exists. Preserve it and follow TERMINAL_SETUP.md for changes.')
    status = json.loads(subprocess.check_output(['tailscale', 'status', '--json']))
    dns = status['Self']['DNSName'].rstrip('.')
    if not dns or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-.' for c in dns):
        sys.exit('Could not determine the private Tailscale hostname.')
    key = Path('/var/lib/power-control-terminal/id_ed25519')
    if not key.exists():
        subprocess.run(['runuser', '-u', 'power-terminal', '--', 'ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(key)], check=True)
    public = key.with_suffix('.pub').read_text().strip()
    sshdir = Path(user.pw_dir) / '.ssh'
    sshdir.mkdir(mode=0o700, exist_ok=True)
    if sshdir.is_symlink():
        sys.exit('Review the account SSH directory manually; it is a symlink.')
    os.chown(sshdir, user.pw_uid, user.pw_gid)
    auth = sshdir / 'authorized_keys'
    if auth.is_symlink():
        sys.exit('Review authorized_keys manually; it is a symlink.')
    existing = auth.read_text() if auth.exists() else ''
    if public.split()[1] not in existing:
        with auth.open('a') as handle:
            handle.write('\nno-agent-forwarding,no-port-forwarding,no-X11-forwarding ' + public + '\n')
    os.chmod(auth, 0o600)
    os.chown(auth, user.pw_uid, user.pw_gid)
    host_public = Path('/etc/ssh/ssh_host_ed25519_key.pub').read_text().strip().split()
    known = Path('/etc/power-control-terminal/known_hosts')
    known.write_text('127.0.0.1 ' + ' '.join(host_public[:2]) + '\n')
    ssh_path.write_text(f'Host controller\n  HostName 127.0.0.1\n  User {username}\n  IdentityFile {key}\n  IdentitiesOnly yes\n  UserKnownHostsFile {known}\n')
    config_path.write_text(json.dumps({'origin': f'https://{dns}:8444', 'targets': {'server': {'alias': 'controller', 'label': f'{username}@{dns}'}}}, indent=2) + '\n')
    for path in (known, ssh_path, config_path):
        os.chmod(path, 0o640)
        os.chown(path, 0, service.pw_gid)
    subprocess.run(['runuser', '-u', 'power-terminal', '--', 'ssh', '-F', str(ssh_path), '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes', 'controller', 'id', '-un'], check=True)
    subprocess.run(['systemctl', 'enable', '--now', 'power-control-terminal.service'], check=True)
    print('Controller terminal enabled. Follow TERMINAL_SETUP.md to switch the private app route and add the laptop.')


if __name__ == '__main__':
    main()
