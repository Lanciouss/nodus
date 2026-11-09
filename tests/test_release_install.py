from contextlib import contextmanager, ExitStack
from io import BytesIO
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import stat
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('nodus_install', ROOT / 'release/install.py')
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        previous_umask = os.umask(0o022)
        self.addCleanup(os.umask, previous_umask)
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

    def fixture_directory(self, path, validator):
        # The disposable installation root stands in for /; never depend on
        # ownership or permissions of the host's temporary-directory ancestors.
        if path in self.root.parents:
            return
        self.assertTrue(path.is_relative_to(self.root), str(path))
        validator(path, {os.getuid()})

    def snapshot(self):
        result = {}
        for path in [self.root, *self.root.rglob('*')]:
            info = path.lstat()
            content = (os.readlink(path) if stat.S_ISLNK(info.st_mode) else
                       installer.sha(path.read_bytes()) if stat.S_ISREG(info.st_mode) else None)
            result[str(path.relative_to(self.root))] = (
                info.st_ino, info.st_mtime_ns, info.st_mode, info.st_uid, info.st_nlink, content)
        return result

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
             patch.object(installer, 'directory', side_effect=lambda path, owners: self.fixture_directory(path, directory)), \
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
             patch.object(installer, 'directory', side_effect=lambda path, owners: self.fixture_directory(path, directory)), \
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
             patch.object(installer, 'directory', side_effect=lambda path, owners: self.fixture_directory(path, directory)), \
             patch.object(installer, 'read_file', side_effect=lambda path, owners: read(path, {os.getuid()})), \
             patch.object(installer, 'systemctl', side_effect=lambda *args: order.append(args)), \
             patch.object(installer.subprocess, 'run', side_effect=retire):
            installer.restore(backup)
        self.assertFalse(targets['owner_accounts.py'].exists())
        self.assertEqual(targets['api.py'].read_bytes(), b'old source\n')
        self.assertIn('retired', order)
        self.assertEqual(order[-1], ('restart', *installer.SERVICES))

    @contextmanager
    def installation(self, *, missing_new=True, healthy=True):
        legacy = {'api.py', 'owner_accounts.py', 'http_security.py', 'legacy_v4.py', 'terminal_gateway.py'}
        additions = {'agent_hub.py', 'ai_connection_policy.py', 'ai_connection_service.py',
                     'ai_connections_http.py', 'hermes_gateway_probe.py', 'ai_review_queue.py'}
        for name in additions:
            self.payload[name] = b'pass\n'
            self.manifest['files'][name] = installer.sha(self.payload[name])
            self.manifest['supportedInstalled'][name] = []
            (self.stage / name).write_bytes(self.payload[name])
        targets = {name: self.root / 'installed' / name for name in legacy | additions}
        previous = {}
        for name, path in targets.items():
            path.parent.mkdir(exist_ok=True)
            previous[name] = None if missing_new and name in additions else b'previous\n'
            if previous[name] is not None:
                path.write_bytes(previous[name])
                self.manifest['supportedInstalled'][name] = [installer.sha(previous[name])]
        self.write_manifest()
        dropin = self.root / 'dropins/30-nodus-release.conf'
        dropin.parent.mkdir()
        dropin.write_bytes(b'[Service]\nEnvironment=POWER_CONTROL_WEB_ROOT=/old\n')
        releases = self.root / 'releases'
        (releases / 'old').mkdir(parents=True)
        (releases / 'old/index.html').write_bytes(b'unchanged web')
        private = self.root / 'owner-config-schedules.json'
        private.write_bytes(b'private state')
        backups = self.root / 'backups'; backups.mkdir(mode=0o700)
        read, directory = installer.read_file, installer.directory
        routing = json.dumps({'Web': {'fixture.ts.net:8444': {'Handlers': {'/': {'Proxy': 'http://127.0.0.1:8767'}}}}}).encode()
        def safe_read(path, owners):
            if path.parent == Path('/usr/local/sbin'):
                return b'reviewed bridge fixture'
            self.assertTrue(path.is_relative_to(self.root), str(path))
            return read(path, {os.getuid()})
        with ExitStack() as stack:
            stack.enter_context(patch.multiple(installer, TARGETS=targets, DROPIN=dropin,
                BACKUPS=backups, RELEASES=releases, __file__=str(self.stage / 'install.py')))
            stack.enter_context(patch.object(installer, 'read_file', side_effect=safe_read))
            stack.enter_context(patch.object(installer, 'directory', side_effect=lambda p, o: self.fixture_directory(p, directory)))
            stack.enter_context(patch.object(installer.os, 'geteuid', return_value=0))
            stack.enter_context(patch.object(installer, 'systemctl'))
            stack.enter_context(patch.object(installer.subprocess, 'check_output', side_effect=lambda a, **kw: '3.14.5' if kw.get('text') else routing))
            stack.enter_context(patch.object(installer, 'health', return_value=healthy))
            stack.enter_context(patch.object(installer.time, 'sleep'))
            stack.enter_context(patch('sys.argv', ['install.py']))
            yield targets, previous, dropin, releases, backups
        self.assertEqual(private.read_bytes(), b'private state')

    def test_first_install_of_runtime_modules_then_rollback_removes_them(self):
        with self.installation() as (targets, previous, dropin, releases, backups):
            installer.main()
            for name, path in targets.items():
                self.assertEqual(path.read_bytes(), self.payload[name])
            installer.restore(next(backups.iterdir()))
            for name, path in targets.items():
                if previous[name] is None:
                    self.assertFalse(path.exists(), name)
                else:
                    self.assertEqual(path.read_bytes(), previous[name])

    def test_backend_only_install_and_rollback_never_touch_web(self):
        with self.installation() as (targets, previous, dropin, releases, backups):
            self.manifest['mode'] = 'backend-only'
            for name in list(self.payload):
                if name.startswith('dist/'):
                    del self.payload[name]
                    del self.manifest['files'][name]
            self.write_manifest()
            paths = [dropin, releases, releases / 'old', releases / 'old/index.html']
            before = {p: (p.stat().st_ino, p.stat().st_mtime_ns) for p in paths}
            installer.main()
            self.assertEqual(set(releases.iterdir()), {releases / 'old'})
            with patch('sys.argv', ['install.py', '--rollback', str(next(backups.iterdir()))]):
                installer.main()
            self.assertFalse(any(c.args[0] == 'enable' for c in installer.systemctl.call_args_list))
            self.assertEqual(before, {p: (p.stat().st_ino, p.stat().st_mtime_ns) for p in paths})
            self.assertEqual((releases / 'old/index.html').read_bytes(), b'unchanged web')
            self.assertIn(b'/old', dropin.read_bytes())

    def test_backend_only_health_accepts_unchanged_web_version(self):
        health = installer.health
        with self.installation() as (_, _, _, _, _):
            self.manifest['mode'] = 'backend-only'
            self.manifest['files'] = {k: v for k, v in self.manifest['files'].items() if not k.startswith('dist/')}
            self.write_manifest()
            def response(url, **kwargs):
                return BytesIO(b'{"apiVersion":1}' if url.endswith('/v1/health') else b'{"version":"old-web"}')
            with patch.object(installer, 'health', side_effect=health), patch.object(installer, 'urlopen', side_effect=response) as request:
                installer.main()
            self.assertEqual([c.args[0] for c in request.call_args_list],
                ['http://127.0.0.1:8766/v1/health', 'http://127.0.0.1:8767/v1/health'])

    def test_required_missing_backup_is_rejected_before_any_write(self):
        with self.installation() as (targets, _, _, _, backups):
            installer.main()
            backup = next(backups.iterdir())
            state = json.loads((backup / 'backup.json').read_text())
            state['terminal_gateway.py'] = None
            (backup / 'backup.json').write_text(json.dumps(state))
            with patch.object(installer, 'atomic') as write:
                with self.assertRaisesRegex(ValueError, 'required source'):
                    installer.restore(backup)
                write.assert_not_called()
            installer.systemctl.reset_mock()
            state['owner_accounts.py'] = None
            (backup / 'backup.json').write_text(json.dumps(state))
            with patch.object(installer.subprocess, 'run') as retire:
                with self.assertRaises(ValueError):
                    installer.restore(backup)
                retire.assert_not_called()
                installer.systemctl.assert_not_called()

    def test_legacy_full_release_and_backup_are_explicitly_supported(self):
        with self.installation(missing_new=False) as (targets, previous, dropin, releases, backups):
            legacy = {'api.py', 'owner_accounts.py', 'http_security.py', 'legacy_v4.py', 'terminal_gateway.py'}
            self.manifest['files'] = {k: v for k, v in self.manifest['files'].items() if k in legacy or k.startswith('dist/')}
            self.manifest['supportedInstalled'] = {k: v for k, v in self.manifest['supportedInstalled'].items() if k in legacy}
            self.write_manifest()
            installer.main()
            for name in set(targets) - legacy:
                self.assertEqual(targets[name].read_bytes(), previous[name])
            self.assertIn(b'1.0.0', dropin.read_bytes())
            backup = next(backups.iterdir())
            self.assertEqual(set(json.loads((backup / 'backup.json').read_text())), legacy | {'web-dropin'})
            installer.restore(backup)
            for name, path in targets.items():
                self.assertEqual(path.read_bytes(), previous[name])
            state = json.loads((backup / 'backup.json').read_text())
            del state['http_security.py']
            (backup / 'backup.json').write_text(json.dumps(state))
            with patch.object(installer, 'atomic') as write:
                with self.assertRaisesRegex(ValueError, 'rollback manifest'):
                    installer.restore(backup)
                write.assert_not_called()

    def test_supported_history_requires_lists_of_sha256_values(self):
        for bad in ('', None, {}, [7], ['not-a-digest']):
            with self.subTest(bad=bad):
                self.manifest['supportedInstalled']['agent_hub.py'] = bad
                self.write_manifest()
                with self.assertRaisesRegex(ValueError, 'supported installation'):
                    installer.verify(self.stage, {os.getuid()})

    def failed_new_module_activation(self, backend_only):
        with self.installation(healthy=False) as (targets, previous, dropin, releases, backups):
            if backend_only:
                self.manifest['mode'] = 'backend-only'
                self.manifest['files'] = {k: v for k, v in self.manifest['files'].items() if not k.startswith('dist/')}
                self.write_manifest()
            before = (dropin.stat().st_ino, dropin.stat().st_mtime_ns)
            with self.assertRaisesRegex(RuntimeError, 'health checks'):
                installer.main()
            for name, path in targets.items():
                self.assertEqual(path.read_bytes() if path.exists() else None, previous[name])
            self.assertIn(b'/old', dropin.read_bytes())
            if backend_only:
                self.assertEqual(before, (dropin.stat().st_ino, dropin.stat().st_mtime_ns))
                self.assertEqual(set(releases.iterdir()), {releases / 'old'})

    def test_failed_full_activation_cleans_up_added_modules(self):
        self.failed_new_module_activation(False)

    def test_failed_backend_activation_cleans_up_added_modules(self):
        self.failed_new_module_activation(True)

    def test_unknown_or_unsafe_new_installed_source_is_denied(self):
        with self.installation() as (targets, _, _, _, backups):
            target = targets['agent_hub.py']
            target.write_bytes(b'unknown modification')
            with self.assertRaisesRegex(ValueError, 'unrecognized'):
                installer.main()
            target.unlink()
            target.symlink_to(self.stage / 'agent_hub.py')
            with self.assertRaises(OSError):
                installer.main()
            target.unlink()
            target.write_bytes(self.payload['agent_hub.py']); target.chmod(0o666)
            with self.assertRaisesRegex(ValueError, 'Unsafe file'):
                installer.main()
            self.assertEqual(list(backups.iterdir()), [])
            installer.systemctl.assert_not_called()

    def test_backend_manifest_rejects_web_unknown_paths_and_missing_modules(self):
        self.manifest['mode'] = 'backend-only'
        self.write_manifest()
        with self.assertRaises(ValueError):
            installer.verify(self.stage, {os.getuid()})
        self.manifest['files'] = {k: v for k, v in self.manifest['files'].items() if not k.startswith('dist/')}
        valid = dict(self.manifest['files'])
        for name in ('api.py', 'agent_hub.py', 'ai_connections_http.py'):
            self.manifest['files'] = dict(valid); del self.manifest['files'][name]
            self.write_manifest()
            with self.assertRaises(ValueError):
                installer.verify(self.stage, {os.getuid()})
        self.manifest['files'] = dict(valid, **{'../escape.py': '0' * 64})
        self.write_manifest()
        with self.assertRaises(ValueError):
            installer.verify(self.stage, {os.getuid()})
        self.manifest['files'] = valid
        self.write_manifest()
        (self.stage / 'ai_connections_http.py').write_bytes(b'tampered')
        with self.assertRaisesRegex(ValueError, 'checksum'):
            installer.verify(self.stage, {os.getuid()})

    def test_tampered_backup_is_verified_in_full_before_restoring(self):
        with self.installation() as (_, _, _, _, backups):
            installer.main()
            backup = next(backups.iterdir())
            (backup / 'terminal_gateway.py').write_bytes(b'tampered')
            with patch.object(installer, 'atomic') as write:
                with self.assertRaisesRegex(ValueError, 'checksum'):
                    installer.restore(backup)
                write.assert_not_called()

    def test_backend_only_preserves_unit_enablement_and_strict_manifest_shapes(self):
        with self.installation() as (_, _, _, _, backups):
            self.manifest['mode'] = 'backend-only'
            self.manifest['files'] = {k: v for k, v in self.manifest['files'].items() if not k.startswith('dist/')}
            self.write_manifest()
            installer.main()
            self.assertFalse(any(c.args[0] == 'enable' for c in installer.systemctl.call_args_list))
            backup = next(backups.iterdir())
            for bad in ([], None, 1, {'mode': 'unknown'}):
                (self.stage / 'release.json').write_text(json.dumps(bad))
                (backup / 'backup.json').write_text(json.dumps(bad))
                with self.assertRaises(ValueError):
                    installer.verify(self.stage, {os.getuid()})
                with self.assertRaises(ValueError):
                    installer.restore(backup)

    def assert_unsafe_rollback_destination(self, defect, *, delete=False, pre_account=False, web=False):
        with self.installation() as (targets, _, dropin, _, backups):
            if not web:
                self.manifest['mode'] = 'backend-only'
                self.manifest['files'] = {k: v for k, v in self.manifest['files'].items() if not k.startswith('dist/')}
                self.write_manifest()
            installer.main()
            backup = next(backups.iterdir())
            state = json.loads((backup / 'backup.json').read_text())
            if pre_account:
                (state if web else state['files'])['owner_accounts.py'] = None
            if web and delete:
                state['web-dropin'] = None
            (backup / 'backup.json').write_text(json.dumps(state))

            # Keep the bad destination last, after both writes and deletions.
            outer = self.root / 'tree'
            outer.mkdir()
            targets['api.py'].parent.rename(outer / 'installed')
            ordered = {name: outer / 'installed' / name for name in sorted(targets)}
            name = 'hermes_gateway_probe.py' if delete else 'terminal_gateway.py'
            bad = dropin if web else ordered.pop(name)
            if not web:
                ordered[name] = bad
            if defect in ('parent-symlink', 'ancestor-symlink'):
                parent = outer if defect == 'ancestor-symlink' else bad.parent
                original = self.root / 'original-installed'
                redirected = self.root / 'redirected-installed'
                parent.rename(original)
                shutil.copytree(original, redirected)
                if defect == 'parent-symlink':
                    redirected.chmod(0o777)
                parent.symlink_to(redirected, target_is_directory=True)
            elif defect in ('writable-parent', 'writable-ancestor'):
                (bad.parent if defect == 'writable-parent' else outer).chmod(0o777)
            elif defect == 'directory-leaf':
                bad.unlink()
                bad.mkdir()
            elif defect == 'symlink-leaf':
                bad.unlink()
                bad.symlink_to(self.stage / 'api.py')
            elif defect == 'writable-leaf':
                bad.chmod(0o666)
            else:
                self.fail('Unknown destination defect: ' + defect)
            before = self.snapshot()
            installer.systemctl.reset_mock()
            error = None
            with patch.object(installer, 'TARGETS', ordered), \
                 patch.object(installer, 'atomic', wraps=installer.atomic) as write, \
                 patch.object(installer.subprocess, 'run') as retire:
                try:
                    installer.restore(backup)
                except (ValueError, OSError) as caught:
                    error = caught
                self.assertEqual(self.snapshot(), before, 'Unsafe rollback mutated the installation')
                write.assert_not_called()
                retire.assert_not_called()
                installer.systemctl.assert_not_called()
                self.assertIsNotNone(error, 'Unsafe rollback destination was accepted')

    def test_rollback_rejects_parent_symlink_before_any_mutation(self):
        self.assert_unsafe_rollback_destination('parent-symlink')

    def test_rollback_rejects_ancestor_symlink_before_any_mutation(self):
        self.assert_unsafe_rollback_destination('ancestor-symlink')

    def test_rollback_rejects_writable_parent_before_any_mutation(self):
        self.assert_unsafe_rollback_destination('writable-parent')

    def test_rollback_rejects_writable_ancestor_before_any_mutation(self):
        self.assert_unsafe_rollback_destination('writable-ancestor')

    def test_rollback_rejects_directory_write_leaf_before_any_mutation(self):
        self.assert_unsafe_rollback_destination('directory-leaf')

    def test_rollback_rejects_directory_delete_leaf_before_any_mutation(self):
        self.assert_unsafe_rollback_destination('directory-leaf', delete=True)

    def test_rollback_rejects_symlink_write_leaf_before_any_mutation(self):
        self.assert_unsafe_rollback_destination('symlink-leaf')

    def test_rollback_rejects_symlink_delete_leaf_before_any_mutation(self):
        self.assert_unsafe_rollback_destination('symlink-leaf', delete=True)

    def test_rollback_rejects_writable_write_leaf_before_any_mutation(self):
        self.assert_unsafe_rollback_destination('writable-leaf')

    def test_rollback_rejects_writable_delete_leaf_before_any_mutation(self):
        self.assert_unsafe_rollback_destination('writable-leaf', delete=True)

    def test_rollback_rejects_late_directory_before_retiring_sessions(self):
        self.assert_unsafe_rollback_destination('directory-leaf', pre_account=True)

    def test_rollback_rejects_directory_web_write_before_any_mutation(self):
        self.assert_unsafe_rollback_destination('directory-leaf', web=True)

    def test_rollback_rejects_directory_web_delete_before_any_mutation(self):
        self.assert_unsafe_rollback_destination('directory-leaf', web=True, delete=True)

    def test_manual_rollback_contends_before_validation_or_mutation(self):
        with self.installation() as (targets, _, _, _, backups):
            installer.main()
            backup = next(backups.iterdir())
            state = json.loads((backup / 'backup.json').read_text())
            state['owner_accounts.py'] = None
            (backup / 'backup.json').write_text(json.dumps(state))
            before = self.snapshot()
            installer.systemctl.reset_mock()
            with (targets['api.py'].parent / '.nodus-upgrade.lock').open('r+') as held, \
                 patch('sys.argv', ['install.py', '--rollback', str(backup)]), \
                 patch.object(installer, 'restore', wraps=installer.restore) as restore, \
                 patch.object(installer.subprocess, 'run') as retire:
                fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
                with self.assertRaises(BlockingIOError):
                    installer.main()
                restore.assert_not_called()
                retire.assert_not_called()
                installer.systemctl.assert_not_called()
                self.assertEqual(self.snapshot(), before)

    def test_manual_rollback_holds_lock_through_restore_and_releases_it(self):
        with self.installation() as (targets, previous, _, _, backups):
            installer.main()
            backup = next(backups.iterdir())
            state = json.loads((backup / 'backup.json').read_text())
            state['owner_accounts.py'] = None
            (backup / 'backup.json').write_text(json.dumps(state))
            previous['owner_accounts.py'] = None
            lock_path = targets['api.py'].parent / '.nodus-upgrade.lock'
            read, atomic = installer.read_file, installer.atomic
            checked = set()
            def held(phase):
                with lock_path.open('r+') as competing:
                    with self.assertRaises(BlockingIOError):
                        fcntl.flock(competing, fcntl.LOCK_EX | fcntl.LOCK_NB)
                checked.add(phase)
            def read_locked(path, owners):
                if path == backup / 'backup.json':
                    held('validation')
                return read(path, owners)
            def write_locked(path, data):
                held('write')
                atomic(path, data)
            with patch('sys.argv', ['install.py', '--rollback', str(backup)]), \
                 patch.object(installer, 'read_file', side_effect=read_locked), \
                 patch.object(installer, 'atomic', side_effect=write_locked), \
                 patch.object(installer.subprocess, 'run', side_effect=lambda *a, **kw: held('retirement')), \
                 patch.object(installer, 'systemctl', side_effect=lambda *a: held('service')):
                installer.main()
            self.assertEqual(checked, {'validation', 'write', 'retirement', 'service'})
            for name, path in targets.items():
                self.assertEqual(path.read_bytes() if path.exists() else None, previous[name])
            with lock_path.open('r+') as released:
                fcntl.flock(released, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def assert_manual_rollback_rejects_unsafe_lock(self, defect):
        with self.installation() as (targets, _, _, _, backups):
            installer.main()
            backup = next(backups.iterdir())
            lock = targets['api.py'].parent / '.nodus-upgrade.lock'
            lock.unlink()
            if defect == 'symlink':
                lock.symlink_to(targets['api.py'])
            elif defect == 'writable':
                lock.write_bytes(b'lock'); lock.chmod(0o666)
            elif defect == 'hardlink':
                lock.hardlink_to(targets['api.py'])
            elif defect == 'fifo':
                os.mkfifo(lock, 0o600)
            elif defect == 'directory':
                lock.mkdir()
            else:
                self.fail('Unknown lock defect: ' + defect)
            installer.systemctl.reset_mock()
            before = self.snapshot()
            with patch('sys.argv', ['install.py', '--rollback', str(backup)]), \
                 patch.object(installer, 'restore', wraps=installer.restore) as restore:
                with self.assertRaises((OSError, ValueError)):
                    installer.main()
                restore.assert_not_called()
                installer.systemctl.assert_not_called()
                self.assertEqual(self.snapshot(), before)

    def test_manual_rollback_rejects_symlink_lock(self):
        self.assert_manual_rollback_rejects_unsafe_lock('symlink')

    def test_manual_rollback_rejects_writable_lock(self):
        self.assert_manual_rollback_rejects_unsafe_lock('writable')

    def test_manual_rollback_rejects_hardlinked_lock(self):
        self.assert_manual_rollback_rejects_unsafe_lock('hardlink')

    def test_manual_rollback_rejects_fifo_lock(self):
        self.assert_manual_rollback_rejects_unsafe_lock('fifo')

    def test_manual_rollback_rejects_directory_lock(self):
        self.assert_manual_rollback_rejects_unsafe_lock('directory')

    def test_original_full_health_still_requires_matching_web_version(self):
        with patch.object(installer, 'urlopen', side_effect=lambda url, **kw: BytesIO(
                b'{"apiVersion":1}' if url.endswith('/v1/health') else b'{"version":"old"}')):
            self.assertFalse(installer.health('1.0.0'))
            self.assertTrue(installer.health('1.0.0', backend_only=True))
        with patch.object(installer, 'urlopen', return_value=BytesIO(b'{"apiVersion":2}')):
            self.assertFalse(installer.health('1.0.0', backend_only=True))

if __name__ == '__main__':
    unittest.main()
