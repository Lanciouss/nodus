#!/usr/bin/env python3
"""Add a separate, key-only laptop shell without changing its power endpoint."""
import argparse
import base64
import ipaddress
import json
import os
from pathlib import Path
import pwd
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

STAGE = 'nodus-laptop-terminal-setup'
MARKER = '# Managed by Nodus laptop terminal setup\n'
ALIAS = 'nodus-laptop-terminal'
KEY = Path('/var/lib/power-control-terminal/laptop_ed25519')
SSH_CONFIG = Path('/etc/power-control-terminal/ssh_config')
API_CONFIG = Path('/etc/power-control-terminal.json')
KNOWN = Path('/etc/power-control-terminal/laptop_known_hosts')
LAPTOP_DIR = Path('/etc/nodus-laptop-terminal')
LAPTOP_CONFIG = LAPTOP_DIR / 'sshd_config'
UNIT = Path('/etc/systemd/system/nodus-laptop-terminal.service')
UFW_RULES = Path('/etc/ufw/user.rules')


def run(*args, **kwargs):
    return subprocess.run(args, check=True, timeout=40, **kwargs)


def public_key(text):
    fields = text.strip().split()
    if len(fields) < 2 or fields[0] != 'ssh-ed25519':
        raise ValueError('Expected an Ed25519 public key.')
    raw = base64.b64decode(fields[1], validate=True)
    if len(raw) != 51 or raw[:19] != b'\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20':
        raise ValueError('Invalid Ed25519 public key.')
    return ' '.join(fields[:2])


def validate(plan):
    for field in ('controller_address', 'laptop_address'):
        address = ipaddress.IPv4Address(plan[field])
        if not address.is_private or address.is_loopback or address.is_unspecified or address.is_multicast:
            raise ValueError('Use private LAN IPv4 addresses for this setup.')
    if plan['controller_address'] == plan['laptop_address']:
        raise ValueError('The laptop and controller must be different devices.')
    if not re.fullmatch(r'[a-z_][a-z0-9_-]{0,31}', plan['laptop_user']) or plan['laptop_user'] == 'root':
        raise ValueError('Choose the laptop normal account, not root.')
    if type(plan['port']) is not int or not 1024 <= plan['port'] <= 65535 or plan['port'] == 2222:
        raise ValueError('Use a separate unprivileged port; 2222 is reserved for power control.')
    if not re.fullmatch(r'[a-zA-Z0-9_.:-]{1,15}', plan['laptop_interface']):
        raise ValueError('Set the laptop LAN interface name, such as enp5s0.')
    return plan


def safe_file(path):
    if any(parent.is_symlink() for parent in (path, *path.parents)):
        raise ValueError(f'Refusing symlink: {path}')
    if path.exists() and not path.is_file():
        raise ValueError(f'Expected a regular file: {path}')


def write(path, content, mode=0o600, uid=0, gid=0):
    safe_file(path)
    fd, temp = tempfile.mkstemp(prefix='.' + path.name, dir=path.parent)
    try:
        with os.fdopen(fd, 'w') as handle:
            handle.write(content)
            os.fchmod(handle.fileno(), mode)
            os.fchown(handle.fileno(), uid, gid)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)


def backup(paths):
    directory = Path(tempfile.mkdtemp(prefix='nodus-laptop-terminal-', dir='/var/backups'))
    for path in paths:
        safe_file(path)
        if path.exists():
            shutil.copy2(path, directory / path.name)
    print(f'Backup: {directory}', flush=True)
    return directory


def configure_firewall(plan):
    if not shutil.which('ufw'):
        return None
    status = run('ufw', 'status', capture_output=True, text=True,
                 env={**os.environ, 'LC_ALL': 'C'}).stdout.splitlines()
    if 'Status: inactive' in status:
        return None
    if 'Status: active' not in status:
        raise ValueError('Could not determine firewall status; no rule was added.')
    expected = ['###', 'tuple', '###', 'allow', 'tcp', str(plan['port']),
                plan['laptop_address'], 'any', plan['controller_address'], 'in_' + plan['laptop_interface']]
    if any(line.split()[:10] == expected for line in UFW_RULES.read_text().splitlines()):
        return None
    rule = ['allow', 'in', 'on', plan['laptop_interface'], 'proto', 'tcp',
            'from', plan['controller_address'], 'to', plan['laptop_address'],
            'port', str(plan['port']), 'comment', 'Nodus laptop terminal']
    run('ufw', *rule)
    return rule


def ssh_block(plan):
    return (MARKER + f'Host {ALIAS}\n'
            f'  HostName {plan["laptop_address"]}\n  Port {plan["port"]}\n'
            f'  User {plan["laptop_user"]}\n  IdentityFile {KEY}\n'
            f'  UserKnownHostsFile {KNOWN}\n  GlobalKnownHostsFile /dev/null\n'
            '  IdentitiesOnly yes\n  StrictHostKeyChecking yes\n  BatchMode yes\n'
            '  ConnectTimeout 8\n  ConnectionAttempts 1\n  ProxyCommand none\n'
            '  ProxyJump none\n  PermitLocalCommand no\n  ForwardAgent no\n'
            '  ClearAllForwardings yes\n\n')


def controller_config(plan, original, ssh_original):
    config = json.loads(original)
    target = {'alias': ALIAS, 'label': f'{plan["laptop_user"]}@{plan["laptop_address"]}:{plan["port"]}'}
    if config.get('targets', {}).get('laptop') not in (None, target):
        raise ValueError('A different laptop terminal already exists. Review it before replacing it.')
    block = ssh_block(plan)
    if ALIAS in ssh_original and not ssh_original.startswith(block):
        raise ValueError('An existing laptop SSH alias differs. Review it before replacing it.')
    config.setdefault('targets', {})['laptop'] = target
    return json.dumps(config, indent=2) + '\n', ssh_original if ssh_original.startswith(block) else block + ssh_original


def prepare(stage):
    for path in (API_CONFIG, SSH_CONFIG, KEY, KEY.with_suffix('.pub')):
        safe_file(path)
    if not KEY.exists():
        if KEY.with_suffix('.pub').exists():
            raise ValueError('Public key exists without its private key. Review the previous setup.')
        run('runuser', '-u', 'power-terminal', '--', 'ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(KEY))
    public = public_key(run('ssh-keygen', '-y', '-f', str(KEY), capture_output=True, text=True).stdout)
    owner = pwd.getpwnam(os.environ['SUDO_USER'])
    write(stage / 'client.pub', public + '\n', uid=owner.pw_uid, gid=owner.pw_gid)
    print('Laptop terminal public key prepared. The private key stays on DebianServer.')


def install_laptop(plan, stage):
    account = pwd.getpwnam(plan['laptop_user'])
    if account.pw_uid == 0 or Path(account.pw_shell).name in ('nologin', 'false'):
        raise ValueError('The target account must have a normal login shell.')
    public = public_key((stage / 'client.pub').read_text())
    if LAPTOP_DIR.is_symlink():
        raise ValueError('Refusing a symlink for the laptop SSH directory.')
    LAPTOP_DIR.mkdir(mode=0o755, exist_ok=True)
    if LAPTOP_DIR.stat().st_uid != 0:
        raise ValueError('The laptop SSH directory must belong to root.')
    os.chmod(LAPTOP_DIR, 0o755)
    for path in (LAPTOP_CONFIG, UNIT):
        safe_file(path)
        if path.exists() and not path.read_text().startswith(MARKER):
            raise ValueError(f'Refusing to overwrite an unmanaged file: {path}')
    for path in (LAPTOP_DIR / 'host_ed25519', LAPTOP_DIR / 'host_ed25519.pub', LAPTOP_DIR / 'authorized_keys'):
        safe_file(path)
    host = LAPTOP_DIR / 'host_ed25519'
    if not host.exists():
        run('ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(host))
    auth = (f'from="{plan["controller_address"]}",no-agent-forwarding,no-port-forwarding,'
            f'no-X11-forwarding,no-user-rc {public}\n')
    config = (MARKER + f'Port {plan["port"]}\nListenAddress {plan["laptop_address"]}\n'
              f'HostKey {host}\nPidFile /run/nodus-laptop-terminal.pid\n'
              f'AuthorizedKeysFile {LAPTOP_DIR}/authorized_keys\n'
              f'AllowUsers {plan["laptop_user"]}@{plan["controller_address"]}\n'
              'PermitRootLogin no\nPasswordAuthentication no\nKbdInteractiveAuthentication no\n'
              'PubkeyAuthentication yes\nAuthenticationMethods publickey\nUsePAM yes\n'
              'PermitTTY yes\nDisableForwarding yes\nPermitUserEnvironment no\nPermitUserRC no\nLogLevel ERROR\n')
    unit = (MARKER + '[Unit]\nDescription=Nodus key-only laptop terminal\n'
            'Wants=network-online.target\nAfter=network-online.target\n\n[Service]\n'
            f'ExecStartPre=/usr/bin/sshd -t -f {LAPTOP_CONFIG}\n'
            f'ExecStart=/usr/bin/sshd -D -e -f {LAPTOP_CONFIG}\n'
            'Restart=on-failure\nRestartSec=5\n\n[Install]\nWantedBy=multi-user.target\n')
    files = (LAPTOP_CONFIG, UNIT, LAPTOP_DIR / 'authorized_keys')
    previous = {path: path.read_text() if path.exists() else None for path in files}
    active = subprocess.run(['systemctl', 'is-active', '--quiet', UNIT.name], check=False).returncode == 0
    enabled = subprocess.run(['systemctl', 'is-enabled', '--quiet', UNIT.name], check=False).returncode == 0
    saved = backup(files)
    candidate = LAPTOP_DIR / 'sshd_config.candidate'
    added_rule = None
    try:
        write(candidate, config)
        run('/usr/bin/sshd', '-t', '-f', str(candidate))
        # sshd reads authorized_keys as the login user; it contains only a public key.
        write(LAPTOP_DIR / 'authorized_keys', auth, 0o644)
        write(LAPTOP_CONFIG, config)
        write(UNIT, unit, 0o644)
        run('systemctl', 'daemon-reload')
        run('systemctl', 'enable', '--now', UNIT.name)
        run('systemctl', 'restart', UNIT.name)
        run('systemctl', 'is-active', '--quiet', UNIT.name)
        added_rule = configure_firewall(plan)
    except Exception:
        if added_rule:
            run('ufw', '--force', 'delete', *added_rule)
        subprocess.run(['systemctl', 'stop', UNIT.name], check=False)
        if not enabled:
            subprocess.run(['systemctl', 'disable', UNIT.name], check=False)
        for path, content in previous.items():
            if content is None:
                path.unlink(missing_ok=True)
            else:
                write(path, content, 0o600 if path == LAPTOP_CONFIG else 0o644)
        run('systemctl', 'daemon-reload')
        if active:
            run('systemctl', 'restart', UNIT.name)
        print(f'Laptop configuration restored. Backup: {saved}', file=sys.stderr)
        raise
    finally:
        candidate.unlink(missing_ok=True)
    host_public = public_key(run('ssh-keygen', '-y', '-f', str(host), capture_output=True, text=True).stdout)
    owner = pwd.getpwnam(os.environ['SUDO_USER'])
    write(stage / 'host.pub', host_public + '\n', uid=owner.pw_uid, gid=owner.pw_gid)
    print('Laptop terminal endpoint enabled; the existing power endpoint is unchanged.')


def enable(plan, stage):
    original, ssh_original = API_CONFIG.read_text(), SSH_CONFIG.read_text()
    config, ssh = controller_config(plan, original, ssh_original)
    public = public_key((stage / 'host.pub').read_text())
    service = pwd.getpwnam('power-terminal')
    saved = backup((API_CONFIG, SSH_CONFIG, KNOWN))
    candidate = SSH_CONFIG.with_name('laptop_candidate')
    known_original = KNOWN.read_text() if KNOWN.exists() else None
    try:
        write(KNOWN, f'[{plan["laptop_address"]}]:{plan["port"]} {public}\n', 0o640, gid=service.pw_gid)
        write(candidate, ssh, 0o640, gid=service.pw_gid)
        result = run('runuser', '-u', 'power-terminal', '--', 'ssh', '-F', str(candidate),
                     '-tt', ALIAS, 'id -un', capture_output=True, text=True)
        if result.stdout.strip() != plan['laptop_user']:
            raise ValueError('SSH did not return the expected normal account; target was not enabled.')
        print(f'Editing {SSH_CONFIG}: prepend SSH block (lines 1–{len(ssh_block(plan).splitlines())}).', flush=True)
        print(f'Editing {API_CONFIG}: laptop entry in targets; all existing targets retained.', flush=True)
        write(SSH_CONFIG, ssh, 0o640, gid=service.pw_gid)
        write(API_CONFIG, config, 0o640, gid=service.pw_gid)
        run('systemctl', 'restart', 'power-control-terminal.service')
        run('systemctl', 'is-active', '--quiet', 'power-control-terminal.service')
    except Exception:
        write(SSH_CONFIG, ssh_original, 0o640, gid=service.pw_gid)
        write(API_CONFIG, original, 0o640, gid=service.pw_gid)
        if known_original is None:
            KNOWN.unlink(missing_ok=True)
        else:
            write(KNOWN, known_original, 0o640, gid=service.pw_gid)
        run('systemctl', 'restart', 'power-control-terminal.service')
        print(f'Controller configuration restored. Backup: {saved}', file=sys.stderr)
        raise
    finally:
        candidate.unlink(missing_ok=True)
    print(f'Verified interactive SSH as {plan["laptop_user"]}. Open MSI laptop → Terminal → Review connection → Connect terminal.')


def orchestrate(stage, plan):
    controller = plan['controller']
    if not re.fullmatch(r'[a-z_][a-z0-9_-]{0,31}@[a-zA-Z0-9.-]+', controller):
        raise ValueError('Use user@host for the controller SSH destination.')
    options = ['-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes', '-o', 'ConnectTimeout=8']
    remote_home = run('ssh', *options, controller, "python3 -c 'from pathlib import Path; print(Path.home())'", capture_output=True, text=True).stdout.strip()
    if not remote_home.startswith('/') or '\n' in remote_home:
        raise ValueError('Could not determine the controller home directory.')
    remote = remote_home + '/' + STAGE
    run('ssh', *options, controller, 'umask 077; mkdir -p ' + shlex.quote(remote))
    for filename in ('setup-laptop-terminal.py', 'plan.json'):
        run('scp', *options, str(stage / filename), f'{controller}:{remote}/{filename}')
    def remote_step(step):
        command = ['sudo', 'python3', '-I', remote + '/setup-laptop-terminal.py', '--step', step]
        # A real tty lets sudo read the password locally, never through this process.
        subprocess.run(['ssh', '-t', *options, controller, shlex.join(command)], check=True)
    print('This enables a normal-account shell for phones paired to this controller.\n'
          'Enter sudo passwords only at the terminal prompts. Active Nodus shells briefly disconnect.\n', flush=True)
    remote_step('prepare')
    run('scp', *options, f'{controller}:{remote}/client.pub', str(stage / 'client.pub'))
    subprocess.run(['sudo', 'python3', '-I', str(stage / 'setup-laptop-terminal.py'), '--step', 'laptop'], check=True)
    run('scp', *options, str(stage / 'host.pub'), f'{controller}:{remote}/host.pub')
    remote_step('enable')


def configure():
    stage = Path.home() / STAGE
    if stage.is_symlink():
        raise ValueError('The setup directory must not be a symlink.')
    stage.mkdir(mode=0o700, exist_ok=True)
    safe_file(stage / 'plan.json')
    if (stage / 'plan.json').exists():
        validate(json.loads((stage / 'plan.json').read_text()))
        print(f'Resuming the saved setup in {stage}.')
    else:
        controller = input('Controller SSH address (user@host): ').strip()
        if not re.fullmatch(r'[a-z_][a-z0-9_-]{0,31}@[a-zA-Z0-9.-]+', controller):
            raise ValueError('Use user@host for the controller SSH destination.')
        default = controller.split('@', 1)[1]
        try:
            ipaddress.IPv4Address(default)
        except ValueError:
            default = ''
        address = input(f'Controller LAN IPv4 [{default}]: ').strip() or default
        if not ipaddress.IPv4Address(address).is_private:
            raise ValueError('Use the controller LAN IPv4 address.')
        route = json.loads(run('ip', '-j', '-4', 'route', 'get', address, capture_output=True, text=True).stdout)[0]
        user = pwd.getpwuid(os.getuid()).pw_name
        plan = validate({'controller': controller, 'controller_address': address,
                         'laptop_address': route.get('prefsrc', ''), 'laptop_interface': route.get('dev', ''),
                         'laptop_user': user, 'port': 2223})
        print(f'\nLaptop: {user}@{plan["laptop_address"]}:2223 on {plan["laptop_interface"]}\n'
              f'Controller: {controller} (LAN {address})\n'
              'Phones paired to this controller will gain a shell as this laptop user.\n'
              'The setup adds a key-only SSH service and a matching UFW rule if needed.\n'
              'Existing Nodus terminal sessions briefly disconnect.')
        if input('Save and continue? [y/N]: ').strip().lower() != 'y':
            raise ValueError('Cancelled; no system configuration changed.')
        (stage / 'plan.json').write_text(json.dumps(plan, indent=2) + '\n')
        (stage / 'plan.json').chmod(0o600)
    destination = stage / 'setup-laptop-terminal.py'
    safe_file(destination)
    if Path(__file__).resolve() != destination:
        shutil.copy2(Path(__file__).resolve(), destination)
    return stage


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--step', choices=('run', 'prepare', 'laptop', 'enable'), default='run')
    parser.add_argument('--configure', action='store_true', help='Ask for the controller and detect this laptop LAN settings.')
    args = parser.parse_args()
    if args.configure and args.step != 'run':
        parser.error('--configure is only available for the normal setup run.')
    stage = Path(__file__).resolve().parent
    if args.step == 'run':
        if os.geteuid() == 0:
            raise ValueError('Run without sudo; the setup prompts when it needs root.')
        if args.configure:
            stage = configure()
        plan = validate(json.loads((stage / 'plan.json').read_text()))
        orchestrate(stage, plan)
    else:
        if os.geteuid() != 0 or os.environ.get('SUDO_USER', 'root') == 'root':
            raise ValueError('Run this step through sudo from a normal account.')
        plan = validate(json.loads((stage / 'plan.json').read_text()))
        {'prepare': lambda: prepare(stage), 'laptop': lambda: install_laptop(plan, stage), 'enable': lambda: enable(plan, stage)}[args.step]()


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        sys.exit(f'Setup stopped: {error}')
