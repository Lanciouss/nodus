import base64
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('laptop_setup', Path(__file__).with_name('setup-laptop-terminal.py'))
setup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup)

PLAN = {'controller': 'owner@192.168.1.10', 'controller_address': '192.168.1.10',
        'laptop_address': '192.168.1.20', 'laptop_user': 'owner', 'port': 2223, 'laptop_interface': 'enp5s0'}
PUBLIC = 'ssh-ed25519 ' + base64.b64encode(b'\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20' + b'k' * 32).decode()


class LaptopSetupTests(unittest.TestCase):
    def test_validation_rejects_root_injection_public_addresses_and_power_port(self):
        for change in ({'laptop_user': 'root'}, {'laptop_user': 'owner\nForceCommand bad'},
                       {'laptop_address': '8.8.8.8'}, {'controller_address': '127.0.0.1'},
                       {'port': 2222}, {'port': True}, {'laptop_address': PLAN['controller_address']},
                       {'laptop_interface': 'eth0\nallow all'}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                setup.validate({**PLAN, **change})
        self.assertEqual(setup.validate(PLAN), PLAN)

    def test_host_pin_requires_valid_ed25519_key(self):
        self.assertEqual(setup.public_key(PUBLIC + ' a comment'), PUBLIC)
        for key in ('ssh-rsa abc', 'ssh-ed25519 !!!', 'ssh-ed25519 ' + base64.b64encode(b'wrong').decode()):
            with self.subTest(key=key), self.assertRaises(ValueError):
                setup.public_key(key)

    def test_preserves_other_targets_and_is_idempotent(self):
        original = {'origin': 'https://controller.example:8444', 'targets': {'server': {'alias': 'controller', 'label': 'owner@server'}}}
        ssh = 'Host controller\n  HostName 127.0.0.1\n'
        configured, combined = setup.controller_config(PLAN, json.dumps(original), ssh)
        self.assertEqual(json.loads(configured)['targets']['server'], original['targets']['server'])
        self.assertEqual(json.loads(configured)['origin'], original['origin'])
        self.assertTrue(combined.endswith(ssh))
        self.assertEqual(setup.controller_config(PLAN, configured, combined), (configured, combined))
        self.assertIn('StrictHostKeyChecking yes', combined)
        self.assertIn('ProxyCommand none', combined)

    def test_refuses_replacing_existing_target_or_alias(self):
        with self.assertRaises(ValueError):
            setup.controller_config(PLAN, '{"targets":{"laptop":{"alias":"different"}}}', '')
        with self.assertRaises(ValueError):
            setup.controller_config(PLAN, '{"targets":{}}', 'Host nodus-laptop-terminal\n  User somebody-else\n')

    def test_rejects_symlink_parents(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'real').mkdir()
            (root / 'link').symlink_to(root / 'real', target_is_directory=True)
            with self.assertRaises(ValueError):
                setup.safe_file(root / 'link' / 'configuration')

    def controller_case(self, identity, restart_fails=False):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            api, ssh, known = root / 'api.json', root / 'ssh_config', root / 'known'
            original = '{"origin":"https://controller.example:8444","targets":{"server":{"alias":"controller","label":"owner@server"}}}\n'
            api.write_text(original)
            ssh.write_text('Host controller\n  HostName 127.0.0.1\n')
            ssh_original = ssh.read_text()
            (root / 'host.pub').write_text(PUBLIC)
            events = []
            def fake_write(path, text, *args, **kwargs):
                events.append(('write', path.name))
                path.write_text(text)
            def fake_run(*args, **kwargs):
                events.append(args)
                if restart_fails and args[:3] == ('systemctl', 'is-active', '--quiet'):
                    raise subprocess.CalledProcessError(1, args)
                return SimpleNamespace(stdout=identity + '\r\n')
            with patch.multiple(setup, API_CONFIG=api, SSH_CONFIG=ssh, KNOWN=known), \
                 patch.object(setup, 'write', side_effect=fake_write), patch.object(setup, 'run', side_effect=fake_run), \
                 patch.object(setup, 'backup', return_value=root), \
                 patch.object(setup.pwd, 'getpwnam', return_value=SimpleNamespace(pw_gid=123)):
                if identity != PLAN['laptop_user'] or restart_fails:
                    with self.assertRaises((ValueError, subprocess.CalledProcessError)):
                        setup.enable(PLAN, root)
                    self.assertEqual(api.read_text(), original)
                    self.assertEqual(ssh.read_text(), ssh_original)
                    self.assertFalse(known.exists())
                else:
                    setup.enable(PLAN, root)
                    self.assertIn('laptop', json.loads(api.read_text())['targets'])
                    ssh_index = next(i for i, event in enumerate(events) if event[:1] == ('runuser',))
                    config_index = events.index(('write', 'api.json'))
                    self.assertLess(ssh_index, config_index)
                self.assertFalse((root / 'laptop_candidate').exists())

    def test_only_enables_target_after_expected_interactive_identity(self):
        self.controller_case('owner')

    def test_failed_identity_restores_controller(self):
        self.controller_case('root')

    def test_failed_service_restores_controller(self):
        self.controller_case('owner', restart_fails=True)

    def laptop_case(self, fail=False):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            sshdir = root / 'ssh'
            config = sshdir / 'sshd_config'
            unit = root / 'nodus-laptop-terminal.service'
            (root / 'client.pub').write_text(PUBLIC)
            writes = {}
            calls = []
            stat = Path.stat
            def fake_stat(path, *args, **kwargs):
                result = stat(path, *args, **kwargs)
                return os.stat_result((*result[:4], 0, *result[5:])) if path == sshdir else result
            def fake_write(path, text, mode=0o600, **kwargs):
                writes[path] = (text, mode)
                path.write_text(text)
            def fake_run(*args, **kwargs):
                calls.append(args)
                if fail and args[:3] == ('systemctl', 'is-active', '--quiet'):
                    raise subprocess.CalledProcessError(1, args)
                return SimpleNamespace(stdout=PUBLIC)
            account = SimpleNamespace(pw_uid=1000, pw_gid=1000, pw_shell='/bin/bash')
            with patch.multiple(setup, LAPTOP_DIR=sshdir, LAPTOP_CONFIG=config, UNIT=unit), \
                 patch.object(Path, 'stat', fake_stat), patch.object(setup, 'write', side_effect=fake_write), \
                 patch.object(setup, 'run', side_effect=fake_run), patch.object(setup, 'backup', return_value=root), \
                 patch.object(setup, 'configure_firewall', return_value=None), \
                 patch.object(setup.pwd, 'getpwnam', return_value=account), \
                 patch.dict(setup.os.environ, {'SUDO_USER': 'owner'}), \
                 patch.object(setup.subprocess, 'run', return_value=SimpleNamespace(returncode=1)):
                if fail:
                    with self.assertRaises(subprocess.CalledProcessError):
                        setup.install_laptop(PLAN, root)
                    for path in (unit, config, sshdir / 'authorized_keys'):
                        self.assertFalse(path.exists())
                    self.assertFalse((root / 'host.pub').exists())
                else:
                    setup.install_laptop(PLAN, root)
                    contents = config.read_text()
                    for line in ('Port 2223', 'ListenAddress 192.168.1.20', 'AllowUsers owner@192.168.1.10',
                                 'PermitRootLogin no', 'PasswordAuthentication no', 'PermitTTY yes',
                                 'DisableForwarding yes', 'PermitUserRC no'):
                        self.assertIn(line + '\n', contents)
                    self.assertNotIn('ForceCommand', contents)
                    auth, mode = writes[sshdir / 'authorized_keys']
                    self.assertEqual(mode, 0o644)
                    self.assertTrue(auth.startswith('from="192.168.1.10",'))
                    validation = next(i for i, call in enumerate(calls) if call[0] == '/usr/bin/sshd')
                    restart = next(i for i, call in enumerate(calls) if call[:2] == ('systemctl', 'restart'))
                    self.assertLess(validation, restart)
                self.assertFalse((sshdir / 'sshd_config.candidate').exists())

    def test_laptop_shell_is_key_only_and_restricted_to_controller(self):
        self.laptop_case()

    def test_failed_laptop_service_removes_new_access_configuration(self):
        self.laptop_case(fail=True)

    def test_firewall_adds_only_source_destination_interface_and_port(self):
        with tempfile.TemporaryDirectory() as directory:
            rules = Path(directory) / 'user.rules'
            rules.write_text('### tuple ### allow tcp 2222 192.168.1.20 any 192.168.1.10 in_enp5s0\n')
            with patch.object(setup, 'UFW_RULES', rules), patch.object(setup.shutil, 'which', return_value='/usr/bin/ufw'), \
                 patch.object(setup, 'run', return_value=SimpleNamespace(stdout='Status: active\n')) as execute:
                rule = setup.configure_firewall(PLAN)
                self.assertEqual(rule[:7], ['allow', 'in', 'on', 'enp5s0', 'proto', 'tcp', 'from'])
                self.assertEqual(rule[7:13], ['192.168.1.10', 'to', '192.168.1.20', 'port', '2223', 'comment'])
                self.assertEqual(execute.call_args.args, ('ufw', *rule))
                rules.write_text('### tuple ### allow tcp 2223 192.168.1.20 any 192.168.1.10 in_enp5s0 comment=anything\n')
                execute.reset_mock()
                self.assertIsNone(setup.configure_firewall(PLAN))
                self.assertEqual(execute.call_count, 1)

    def test_inactive_firewall_is_not_enabled_or_changed(self):
        with patch.object(setup.shutil, 'which', return_value='/usr/bin/ufw'), \
             patch.object(setup, 'run', return_value=SimpleNamespace(stdout='Status: inactive\n')) as execute:
            self.assertIsNone(setup.configure_firewall(PLAN))
            self.assertEqual(execute.call_count, 1)


    def test_guided_setup_detects_lan_and_saves_only_public_settings(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(Path, 'home', return_value=Path(directory)), \
                 patch('builtins.input', side_effect=['owner@192.168.1.10', '', 'y']), \
                 patch.object(setup.pwd, 'getpwuid', return_value=SimpleNamespace(pw_name='owner')), \
                 patch.object(setup, 'run', return_value=SimpleNamespace(stdout='[{"prefsrc":"192.168.1.20","dev":"enp5s0"}]')):
                stage = setup.configure()
                self.assertEqual(json.loads((stage / 'plan.json').read_text()), PLAN)
                self.assertEqual((stage / 'plan.json').stat().st_mode & 0o777, 0o600)
                self.assertTrue((stage / 'setup-laptop-terminal.py').is_file())

    def test_guided_setup_cancellation_does_not_save_plan(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(Path, 'home', return_value=Path(directory)), \
                 patch('builtins.input', side_effect=['owner@192.168.1.10', '', 'n']), \
                 patch.object(setup.pwd, 'getpwuid', return_value=SimpleNamespace(pw_name='owner')), \
                 patch.object(setup, 'run', return_value=SimpleNamespace(stdout='[{"prefsrc":"192.168.1.20","dev":"enp5s0"}]')):
                with self.assertRaises(ValueError):
                    setup.configure()
                self.assertFalse((Path(directory) / setup.STAGE / 'plan.json').exists())


if __name__ == '__main__':
    unittest.main()
