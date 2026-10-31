import hashlib
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('nodus_install', ROOT / 'release/install.py')
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.root.chmod(0o700)
        self.stage = self.root / 'stage'
        self.stage.mkdir(mode=0o700)
        self.payload = {name: b'pass\n' for name in installer.TARGETS}
        self.payload.update({'dist/index.html': b'<!doctype html>', 'dist/manifest.json': b'{}',
                             'dist/release.json': b'{"version":"1.0.0"}'})
        self.manifest = {'version': '1.0.0', 'files': {name: hashlib.sha256(data).hexdigest() for name, data in self.payload.items()},
                         'supportedInstalled': {name: [] for name in installer.TARGETS}}
        for name, data in self.payload.items():
            path = self.stage / name
            path.parent.mkdir(exist_ok=True, mode=0o700)
            path.write_bytes(data)
            path.chmod(0o600)
        self.write_manifest()

    def tearDown(self):
        self.temp.cleanup()

    def write_manifest(self):
        (self.stage / 'release.json').write_text(json.dumps(self.manifest))
        (self.stage / 'release.json').chmod(0o600)

    def test_payload_checksums_and_required_files(self):
        _, payload = installer.verify(self.stage, {os.getuid()})
        self.assertEqual(payload, self.payload)
        (self.stage / 'api.py').write_bytes(b'changed\n')
        with self.assertRaisesRegex(ValueError, 'checksum'):
            installer.verify(self.stage, {os.getuid()})

    def test_symlinks_and_traversal_are_rejected(self):
        (self.stage / 'dist/index.html').unlink()
        (self.stage / 'dist/index.html').symlink_to('/etc/passwd')
        with self.assertRaises(OSError):
            installer.verify(self.stage, {os.getuid()})
        (self.stage / 'dist/index.html').unlink()
        (self.stage / 'dist/index.html').write_bytes(self.payload['dist/index.html'])
        self.manifest['files']['dist/../outside'] = '0' * 64
        self.write_manifest()
        with self.assertRaisesRegex(ValueError, 'Invalid release path'):
            installer.verify(self.stage, {os.getuid()})

    def test_writable_release_directory_is_rejected(self):
        self.stage.chmod(0o777)
        with self.assertRaisesRegex(ValueError, 'Unsafe directory'):
            installer.verify(self.stage, {os.getuid()})

    def test_failed_activation_restores_code_and_web_selection(self):
        targets = {name: self.root / 'installed' / name for name in installer.TARGETS}
        previous = {name: b'previous\n' for name in targets}
        previous['web-dropin'] = b'[Service]\nEnvironment=POWER_CONTROL_WEB_ROOT=/old\n'
        for path in targets.values():
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(b'previous\n')
        dropin = self.root / 'dropins/30-nodus-release.conf'
        dropin.parent.mkdir()
        dropin.write_bytes(previous['web-dropin'])
        backups = self.root / 'backups'
        backups.mkdir(mode=0o700)
        read = installer.read_file
        directory = installer.directory
        with patch.multiple(installer, TARGETS=targets, DROPIN=dropin, BACKUPS=backups, RELEASES=self.root / 'releases'), \
             patch.object(installer, 'verify', return_value=(self.manifest, self.payload)), \
             patch.object(installer, 'preflight', return_value=(previous, 'https://controller.example:8444')), \
             patch.object(installer, 'directory', side_effect=lambda path, owners: directory(path, {os.getuid()})), \
             patch.object(installer, 'read_file', side_effect=lambda path, owners: read(path, {os.getuid()})), \
             patch.object(installer.os, 'geteuid', return_value=0), \
             patch.object(installer, 'systemctl') as systemctl, \
             patch.object(installer, 'health', return_value=False), \
             patch.object(installer.time, 'sleep'), \
             patch('sys.argv', ['install.py']):
            with self.assertRaisesRegex(RuntimeError, 'health checks'):
                installer.main()
        for name, path in targets.items():
            self.assertEqual(path.read_bytes(), previous[name])
        self.assertEqual(dropin.read_bytes(), previous['web-dropin'])
        self.assertTrue(any(call.args == ('restart', *installer.SERVICES) for call in systemctl.call_args_list))

    def test_successful_upgrade_and_explicit_rollback_preserve_private_state(self):
        targets = {name: self.root / 'installed' / name for name in installer.TARGETS}
        old = {name: b'previous\n' for name in targets}
        old['web-dropin'] = None
        for path in targets.values():
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(b'previous\n')
        private = self.root / 'pairings-and-schedules.json'
        private.write_bytes(b'private state must not change')
        dropin = self.root / 'dropins/30-nodus-release.conf'
        backups = self.root / 'backups'
        backups.mkdir(mode=0o700)
        read, directory = installer.read_file, installer.directory
        with patch.multiple(installer, TARGETS=targets, DROPIN=dropin, BACKUPS=backups, RELEASES=self.root / 'releases'), \
             patch.object(installer, '__file__', str(self.stage / 'install.py')), \
             patch.object(installer, 'verify', return_value=(self.manifest, self.payload)), \
             patch.object(installer, 'preflight', return_value=(old, 'https://controller.example:8444')), \
             patch.object(installer, 'directory', side_effect=lambda path, owners: directory(path, {os.getuid()})), \
             patch.object(installer, 'read_file', side_effect=lambda path, owners: read(path, {os.getuid()})), \
             patch.object(installer.os, 'geteuid', return_value=0), \
             patch.object(installer, 'systemctl') as systemctl, \
             patch.object(installer, 'health', return_value=True), \
             patch('sys.argv', ['install.py']):
            installer.main()
            for name, path in targets.items():
                self.assertEqual(path.read_bytes(), self.payload[name])
            self.assertIn(b'1.0.0', dropin.read_bytes())
            self.assertEqual(private.read_bytes(), b'private state must not change')
            installer.restore(next(backups.iterdir()))
            for path in targets.values():
                self.assertEqual(path.read_bytes(), b'previous\n')
            self.assertFalse(dropin.exists())
            self.assertEqual(private.read_bytes(), b'private state must not change')
            self.assertTrue(any(call.args == ('enable', *installer.SERVICES) for call in systemctl.call_args_list))

    def test_previous_release_must_be_explicitly_recognized_before_upgrade(self):
        old_api = b'reviewed previous API\n'
        installed = {name: b'pass\n' for name in installer.TARGETS}
        installed['api.py'] = old_api
        routing = json.dumps({'Web': {'fixture.ts.net:8444': {'Handlers': {'/': {'Proxy': 'http://127.0.0.1:8767'}}}}}).encode()
        def read(path, owners):
            return installed.get(path.name, b'bridge\n')
        with patch.object(installer, 'read_file', side_effect=read), patch.object(installer, 'directory'), patch.object(installer, 'DROPIN', self.root / 'missing-dropin'), patch.object(installer.subprocess, 'check_output', side_effect=lambda args, **kwargs: '3.14.5' if kwargs.get('text') else routing):
            with self.assertRaisesRegex(ValueError, 'unrecognized'):
                installer.preflight(self.manifest)
            self.manifest['supportedInstalled']['api.py'].append(hashlib.sha256(old_api).hexdigest())
            previous, origin = installer.preflight(self.manifest)
            self.assertEqual(previous['api.py'], old_api)
            self.assertEqual(origin, 'https://fixture.ts.net:8444')
            installed['api.py'] = b'unknown modification\n'
            with self.assertRaisesRegex(ValueError, 'unrecognized'):
                installer.preflight(self.manifest)


    def test_pre_account_rollback_stops_services_and_retires_sessions_before_restoring_api(self):
        targets = {name: self.root / 'installed' / name for name in installer.TARGETS}
        for path in targets.values():
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(b'new source\n')
        marker = self.root / 'retirement-completed'
        targets['api.py'].write_text("from owner_accounts import retire\nimport sys\nassert sys.argv[1] == 'retire-owner-sessions'\nretire()\n")
        targets['owner_accounts.py'].write_text(f"from pathlib import Path\ndef retire(): Path({str(marker)!r}).write_text('retired')\n")
        new_api = targets['api.py'].read_bytes()
        backups = self.root / 'backups'
        backup = backups / 'nodus-test'
        backup.mkdir(parents=True, mode=0o700)
        state = {}
        for name in targets:
            if name == 'owner_accounts.py':
                state[name] = None
            else:
                (backup / name).write_bytes(b'old source\n')
                state[name] = hashlib.sha256(b'old source\n').hexdigest()
        state['web-dropin'] = None
        (backup / 'backup.json').write_text(json.dumps(state))
        order = []
        read, directory = installer.read_file, installer.directory
        run = installer.subprocess.run
        def retire(args, **kwargs):
            self.assertEqual(args[1:3], ['-I', '-c'])
            self.assertEqual(targets['api.py'].read_bytes(), new_api)
            self.assertEqual(order[-1], ('stop', *installer.SERVICES))
            run(args, **kwargs)
            self.assertEqual(marker.read_text(), 'retired')
            order.append('retired')
        with patch.multiple(installer, TARGETS=targets, BACKUPS=backups, DROPIN=self.root / 'missing-dropin'), \
             patch.object(installer, 'directory', side_effect=lambda path, owners: directory(path, {os.getuid()})), \
             patch.object(installer, 'read_file', side_effect=lambda path, owners: read(path, {os.getuid()})), \
             patch.object(installer, 'systemctl', side_effect=lambda *args: order.append(args)), \
             patch.object(installer.subprocess, 'run', side_effect=retire):
            installer.restore(backup)
        self.assertFalse(targets['owner_accounts.py'].exists())
        self.assertEqual(targets['api.py'].read_bytes(), b'old source\n')
        self.assertIn('retired', order)
        self.assertEqual(order[-1], ('restart', *installer.SERVICES))

if __name__ == '__main__':
    unittest.main()
