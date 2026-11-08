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
        cls.original = subprocess.run(['git', 'show', '5cec2dc0ccef27cf7886af652e841beb1063c0a0:backend/api.py'], cwd=ROOT,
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

    def test_rollback_uninstall_and_reinstall_preserve_configs_and_private_state(self):
        for action in ('rollback', 'uninstall'):
            with self.subTest(action=action):
                self.lifecycle().run('install', apply=True)
                self.lifecycle().run(action, apply=True)
                self.assertEqual((self.root / hub.API).read_bytes(), self.original)
                self.assertFalse((self.root / hub.READER).exists())
                self.assertFalse((self.root / hub.UNIT).exists())
                self.assertFalse((self.root / hub.HOME / 'current').exists())
                self.assert_sentinels()
                self.lifecycle().run(action, apply=True)
                self.lifecycle().run('install', apply=True)
                self.assertEqual(self.lifecycle().run('check')['status'], 'staged')

    def test_tampered_bundle_unsafe_target_or_wrong_pin_never_write(self):
        from unittest.mock import patch
        for mutation in ('pin', 'symlink', 'hardlink', 'foreign-api'):
            with self.subTest(mutation=mutation):
                api = self.root / hub.API
                old = api.read_bytes()
                if mutation == 'symlink':
                    outside = self.root / 'outside'; outside.write_bytes(old)
                    api.unlink(); api.symlink_to(outside)
                elif mutation == 'hardlink': os.link(api, self.root / 'other-link')
                elif mutation == 'foreign-api': api.write_bytes(b'unrelated newer API')
                before = snapshot(self.root)
                candidate = hub.Lifecycle(self.root, self.bundle, '0' * 64 if mutation == 'pin' else self.pin,
                    fixture=True, runner=self.runner)
                with self.assertRaises(hub.Refused): candidate.run('install', apply=True)
                self.assertEqual(snapshot(self.root), before)
                if mutation == 'symlink': api.unlink(); api.write_bytes(old); outside.unlink()
                elif mutation == 'hardlink': (self.root / 'other-link').unlink()
                elif mutation == 'foreign-api': api.write_bytes(old)
        with patch.object(hub, 'sha', return_value='mismatched'):
            with self.assertRaises(hub.Refused): self.lifecycle().run('install', apply=True)
        self.assert_sentinels()

    def test_interrupted_staging_and_repair_keep_original_backup(self):
        self.lifecycle().run('install', apply=True)
        original_backup = (self.root / hub.BACKUP / 'original-api.py').read_bytes()
        (self.root / hub.HOME / 'fixture-v1' / 'herdr_readonly.py').unlink()
        self.assertEqual(self.lifecycle().run('check')['status'], 'damaged')
        self.lifecycle().run('repair', apply=True)
        self.assertEqual(self.lifecycle().run('check')['status'], 'staged')
        self.assertEqual((self.root / hub.BACKUP / 'original-api.py').read_bytes(), original_backup)
        self.assert_sentinels()

    def test_partial_write_failure_restores_original_before_reporting_failure(self):
        from unittest.mock import patch
        actual = hub.Lifecycle.write
        injected = []
        def fail_once(instance, relative, data, mode=0o644):
            if relative == hub.API and not injected:
                injected.append(True)
                raise OSError('synthetic disk failure')
            return actual(instance, relative, data, mode)
        with patch.object(hub.Lifecycle, 'write', fail_once):
            with self.assertRaises(OSError): self.lifecycle().run('install', apply=True)
        self.assertTrue(injected)
        self.assertEqual((self.root / hub.API).read_bytes(), self.original)
        self.assertFalse((self.root / hub.READER).exists())
        self.assert_sentinels()

    def test_disable_only_stops_the_optional_worker_and_does_not_edit_configuration(self):
        self.lifecycle().run('install', apply=True)
        before = snapshot(self.root)
        self.lifecycle().run('disable', apply=True)
        self.assertEqual(snapshot(self.root), before)
        self.assertEqual(self.runner.actions, [('stop', 'nodus-agent-hub-worker.service')])

    def test_fixture_opt_in_and_unchanged_api_guard_cannot_be_bypassed(self):
        (self.root / '.nodus-agent-hub-fixture').unlink()
        with self.assertRaises(hub.Refused): self.lifecycle().run('install', apply=True)
        self.put('.nodus-agent-hub-fixture', b'disposable-only\n', 0o600)
        self.lifecycle().run('install', apply=True)
        (self.root / hub.API).write_bytes(b'a different operator changed this API')
        before = snapshot(self.root)
        with self.assertRaises(hub.Refused): self.lifecycle().run('rollback', apply=True)
        self.assertEqual(snapshot(self.root), before)

    def test_real_payload_tampering_and_oversize_are_rejected_before_staging(self):
        import shutil
        for content in (b'changed worker bytes', b'x' * (1024 * 1024 + 1)):
            with self.subTest(size=len(content)), tempfile.TemporaryDirectory() as temporary:
                bundle = Path(temporary) / 'bundle'
                shutil.copytree(self.bundle, bundle)
                (bundle / 'worker/herdr_readonly.py').write_bytes(content)
                before = snapshot(self.root)
                with self.assertRaises(hub.Refused):
                    hub.Lifecycle(self.root, bundle, self.pin, fixture=True, runner=self.runner).run('install', apply=True)
                self.assertEqual(snapshot(self.root), before)

    def test_interrupted_journal_resumes_but_unknown_journal_paths_cannot_write(self):
        self.lifecycle().run('install', apply=True)
        state_path = self.root / hub.STATE
        state = json.loads(state_path.read_text())
        state['phase'] = 'installing'
        state_path.write_bytes(hub.encoded(state))
        (self.root / hub.HOME / 'current').unlink()
        self.assertEqual(self.lifecycle().run('check')['status'], 'installing')
        self.lifecycle().run('repair', apply=True)
        self.assertEqual(self.lifecycle().run('check')['status'], 'staged')
        state['files']['etc/SHOULD-NOT-EXIST'] = 'a' * 64
        state_path.write_bytes(hub.encoded(state))
        before = snapshot(self.root)
        with self.assertRaises(hub.Refused): self.lifecycle().run('repair', apply=True)
        self.assertEqual(snapshot(self.root), before)

    def test_destination_directory_symlink_and_concurrent_lock_are_refused(self):
        import fcntl
        outside = Path(self.temporary.name).parent / (Path(self.temporary.name).name + '-outside')
        outside.mkdir(mode=0o700)
        self.addCleanup(outside.rmdir)
        (self.root / 'opt').symlink_to(outside, target_is_directory=True)
        before = snapshot(self.root)
        with self.assertRaises(hub.Refused): self.lifecycle().run('install', apply=True)
        self.assertEqual(snapshot(self.root), before)
        self.assertEqual(list(outside.iterdir()), [])
        (self.root / 'opt').unlink()
        self.lifecycle().run('install', apply=True)
        before = snapshot(self.root)
        with (self.root / hub.BACKUP / '.lock').open('rb') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.assertRaises(BlockingIOError): self.lifecycle().run('rollback', apply=True)
            with self.assertRaises(BlockingIOError): self.lifecycle().run('disable', apply=True)
            self.assertEqual(self.runner.actions, [])
        self.assertEqual(snapshot(self.root), before)


    def test_reserved_version_never_creates_partial_selector_or_worker_files(self):
        import shutil
        with tempfile.TemporaryDirectory() as temporary:
            bundle = Path(temporary) / 'bundle'; shutil.copytree(self.bundle, bundle)
            manifest = json.loads((bundle / 'manifest.json').read_text())
            manifest['version'] = 'current'
            raw = hub.encoded(manifest); (bundle / 'manifest.json').write_bytes(raw)
            before = snapshot(self.root)
            with self.assertRaises(hub.Refused):
                hub.Lifecycle(self.root, bundle, digest(raw), fixture=True, runner=self.runner).run('install', apply=True)
            self.assertEqual(snapshot(self.root), before)

    def test_missing_api_is_recovered_only_with_matching_journal_and_original_backup(self):
        for action in ('repair', 'rollback', 'uninstall'):
            with self.subTest(action=action):
                self.lifecycle().run('install', apply=True)
                (self.root / hub.API).unlink()
                self.assertEqual(self.lifecycle().run('check')['status'], 'damaged')
                self.lifecycle().run(action, apply=True)
                expected = (self.bundle / 'controller/api.py').read_bytes() if action == 'repair' else self.original
                self.assertEqual((self.root / hub.API).read_bytes(), expected)
                self.assert_sentinels()
                self.lifecycle().run('rollback', apply=True)
        self.lifecycle().run('install', apply=True)
        (self.root / hub.API).unlink()
        backup = self.root / hub.BACKUP / 'original-api.py'
        backup.write_bytes(b'unrecognized backup')
        before = snapshot(self.root)
        with self.assertRaises(hub.Refused): self.lifecycle().run('repair', apply=True)
        self.assertEqual(snapshot(self.root), before)


class ServiceGuardTests(unittest.TestCase):
    def test_real_runner_refuses_live_or_missing_controller_without_stopping_anything(self):
        from unittest.mock import patch
        for code in (0, 1, 2, 4):
            with self.subTest(code=code), patch.object(hub.subprocess, 'run',
                    return_value=subprocess.CompletedProcess([], code)) as run:
                with self.assertRaises(hub.Refused): hub.SystemRunner.require_offline()
                self.assertEqual(run.call_count, 1)
                self.assertEqual(run.call_args.args[0], ['systemctl', 'is-active', 'power-control-api.service'])
        with patch.object(hub.subprocess, 'run', side_effect=[
                subprocess.CompletedProcess([], 3), subprocess.CompletedProcess([], 0)]) as run:
            with self.assertRaises(hub.Refused): hub.SystemRunner.require_offline()
            self.assertTrue(all(call.args[0][1] == 'is-active' for call in run.call_args_list))

    def test_real_runner_only_has_a_stop_action_for_its_own_optional_worker(self):
        from unittest.mock import patch
        with patch.object(hub.subprocess, 'run', return_value=subprocess.CompletedProcess([], 3)) as run:
            hub.SystemRunner.require_offline()
            self.assertEqual([call.args[0] for call in run.call_args_list], [
                ['systemctl', 'is-active', 'power-control-api.service'],
                ['systemctl', 'is-active', 'nodus-agent-hub-worker.service']])
        with patch.object(hub.subprocess, 'run') as run:
            hub.SystemRunner.stop_worker()
            self.assertEqual(run.call_args.args[0], ['systemctl', 'stop', 'nodus-agent-hub-worker.service'])
            self.assertTrue(run.call_args.kwargs['check'])


if __name__ == '__main__':
    unittest.main()
