"""Lifecycle tests use disposable roots and a non-executing service runner only."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('agent_hub_install', ROOT / 'backend/agent_hub_install.py')
if SPEC and SPEC.loader and Path(SPEC.origin).exists():
    hub = importlib.util.module_from_spec(SPEC)
    SPEC.loader.exec_module(hub)
else:
    hub = None


def digest(data):
    return hashlib.sha256(data).hexdigest()


def snapshot(root):
    return {str(p.relative_to(root)): (p.lstat().st_mode, p.read_bytes())
            for p in root.rglob('*') if p.is_file() and not p.is_symlink()}


class LifecycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workspace = tempfile.TemporaryDirectory()
        cls.bundle = Path(cls.workspace.name) / 'bundle'
        subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/package-agent-hub.py'),
                        '--output', str(cls.bundle), '--version', 'fixture-v1'],
                       check=True, capture_output=True, timeout=15)
        cls.pin = digest((cls.bundle / 'manifest.json').read_bytes())
        cls.original = subprocess.run(['git', 'show', 'HEAD:backend/api.py'], cwd=ROOT,
                                      check=True, capture_output=True, timeout=15).stdout

    @classmethod
    def tearDownClass(cls):
        cls.workspace.cleanup()

    def setUp(self):
        self.assertIsNotNone(hub, 'optional lifecycle implementation missing')
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.put('.nodus-agent-hub-fixture', b'disposable-only\n', 0o600)
        self.put('usr/local/lib/power-control-api/api.py', self.original)
        for path in ['usr/local/lib/power-control-api/owner_accounts.py',
                     'usr/local/share/nodus/releases/selected-web/sentinel.js',
                     'etc/power-control/config.json', 'var/lib/power-control-api/state.json',
                     'var/lib/nodus-agent-hub/worker.json', 'etc/nodus-agent-hub/api.json',
                     'etc/systemd/system/power-control-api.service.d/30-nodus-release.conf']:
            self.put(path, b'unrelated sentinel: do not change\n')
        self.before = snapshot(self.root)
        self.runner = hub.FixtureRunner()

    def put(self, path, data, mode=0o644):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        target.chmod(mode)
        return target

    def lifecycle(self, **options):
        return hub.Lifecycle(self.root, self.bundle, self.pin, fixture=True,
                             runner=self.runner, **options)

    def assert_sentinels(self):
        after = snapshot(self.root)
        for path, item in self.before.items():
            if path != 'usr/local/lib/power-control-api/api.py':
                self.assertEqual(after[path], item, path)

    def test_install_stages_separated_code_preserves_original_and_is_repeatable(self):
        result = self.lifecycle().run('install', apply=True)
        self.assertTrue(result['applied'])
        self.assertEqual(self.runner.actions, [])
        api = self.root / 'usr/local/lib/power-control-api'
        for name in ['api.py', 'agent_hub.py']:
            self.assertEqual((api / name).read_bytes(), (self.bundle / 'controller' / name).read_bytes())
        self.assertFalse((api / 'agent_hub_worker.py').exists())
        self.assertFalse((api / 'herdr_readonly.py').exists())
        worker = self.root / 'opt/nodus-agent-hub/fixture-v1'
        self.assertEqual({p.name for p in worker.iterdir()},
                         {'agent_hub.py', 'agent_hub_worker.py', 'herdr_readonly.py'})
        self.assertEqual((worker.parent / 'current').read_text(), 'fixture-v1\n')
        self.assertFalse((worker.parent / 'current').is_symlink())
        unit = self.root / 'etc/systemd/system/nodus-agent-hub-worker.service'
        self.assertIn('/opt/nodus-agent-hub/fixture-v1/agent_hub_worker.py', unit.read_text())
        backup = self.root / 'var/lib/nodus-agent-hub-install/original-api.py'
        self.assertEqual(backup.read_bytes(), self.original)
        self.assertEqual(backup.stat().st_mode & 0o777, 0o600)
        self.assertEqual(backup.parent.stat().st_mode & 0o777, 0o700)
        self.assert_sentinels()
        installed = snapshot(self.root)
        self.lifecycle().run('install', apply=True)
        self.assertEqual(snapshot(self.root), installed)
        self.assertEqual(self.lifecycle().run('check')['status'], 'staged')

    def test_default_plan_and_check_are_read_only(self):
        for action in ['plan', 'check', 'install', 'disable', 'repair', 'rollback', 'uninstall']:
            report = self.lifecycle().run(action)
            self.assertFalse(report['applied'])
            self.assertIn('API activation is not automated', report['notice'])
            self.assertEqual(snapshot(self.root), self.before)
            self.assertEqual(self.runner.actions, [])


if __name__ == '__main__':
    unittest.main()
