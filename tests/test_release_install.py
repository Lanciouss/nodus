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


if __name__ == '__main__':
    unittest.main()
