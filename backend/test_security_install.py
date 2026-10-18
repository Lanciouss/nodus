import hashlib
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from contextlib import ExitStack, redirect_stdout
from io import StringIO
from unittest.mock import patch


spec = importlib.util.spec_from_file_location("security_install", Path(__file__).with_name("install-security-update.py"))
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.stage = Path(self.temp.name)
        files = {"api.py": b"VERSION = 1\n", "http_security.py": b"SAFE = True\n"}
        for name, data in files.items():
            (self.stage / name).write_bytes(data)
        self.manifest = {"expected_current_api": "0" * 64, "files": {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}}
        (self.stage / "security-manifest.json").write_text(json.dumps(self.manifest))

    def tearDown(self):
        self.temp.cleanup()

    def test_release_requires_matching_content_and_exact_filenames(self):
        manifest, payload = installer.verify_stage(self.stage, {os.getuid()})
        self.assertEqual(set(payload), installer.FILES)
        (self.stage / "api.py").write_text("VERSION = 2\n")
        with self.assertRaisesRegex(RuntimeError, "checksum"):
            installer.verify_stage(self.stage, {os.getuid()})
        self.manifest["files"]["../outside.py"] = "0" * 64
        (self.stage / "security-manifest.json").write_text(json.dumps(self.manifest))
        with self.assertRaisesRegex(RuntimeError, "manifest"):
            installer.verify_stage(self.stage, {os.getuid()})

    def test_symlink_and_writable_release_are_rejected(self):
        original = self.stage / "api.py"
        outside = self.stage / "outside.py"
        original.rename(outside)
        original.symlink_to(outside)
        with self.assertRaises(OSError):
            installer.verify_stage(self.stage, {os.getuid()})
        original.unlink()
        outside.rename(original)
        self.stage.chmod(0o777)
        with self.assertRaisesRegex(RuntimeError, "directory"):
            installer.verify_stage(self.stage, {os.getuid()})
        self.stage.chmod(0o700)

    def test_atomic_install_replaces_a_link_without_modifying_its_target(self):
        protected = self.stage / "protected.txt"
        protected.write_bytes(b"unchanged")
        destination = self.stage / "api.py"
        destination.unlink()
        destination.symlink_to(protected)
        installer.atomic_install(destination, b"reviewed source")
        self.assertFalse(destination.is_symlink())
        self.assertEqual(destination.read_bytes(), b"reviewed source")
        self.assertEqual(protected.read_bytes(), b"unchanged")
        self.assertEqual(list(self.stage.glob(".security-*")), [])

    def test_malformed_manifest_has_a_clear_error(self):
        for manifest in [None, [], {"expected_current_api": "0" * 64, "files": []}]:
            with self.subTest(manifest=manifest):
                (self.stage / "security-manifest.json").write_text(json.dumps(manifest))
                with self.assertRaisesRegex(RuntimeError, "Invalid security release manifest"):
                    installer.verify_stage(self.stage, {os.getuid()})

    def exercise_install(self, health, previous_helper):
        target = self.stage / "installed"
        backups = self.stage / "backups"
        target.mkdir()
        backups.mkdir()
        previous_api = b"VERSION = 0\n"
        (target / "api.py").write_bytes(previous_api)
        if previous_helper is not None:
            (target / "http_security.py").write_bytes(previous_helper)
        self.manifest["expected_current_api"] = installer.digest(previous_api)
        (self.stage / "security-manifest.json").write_text(json.dumps(self.manifest))
        reader = installer.read_regular
        with ExitStack() as stack:
            stack.enter_context(patch.object(installer, "__file__", str(self.stage / "install-security-update.py")))
            stack.enter_context(patch.object(installer, "API_ROOT", target))
            stack.enter_context(patch.object(installer, "BACKUP_ROOT", backups))
            stack.enter_context(patch.object(installer, "trusted_directory"))
            stack.enter_context(patch.object(installer, "read_regular", side_effect=lambda path, owners: reader(path, {os.getuid()})))
            stack.enter_context(patch.object(installer.os, "geteuid", return_value=0))
            stack.enter_context(patch("sys.argv", ["install-security-update.py"]))
            restart = stack.enter_context(patch.object(installer.subprocess, "run"))
            stack.enter_context(patch.object(installer, "healthy", return_value=health))
            stack.enter_context(patch.object(installer.time, "sleep"))
            stack.enter_context(redirect_stdout(StringIO()))
            if health:
                installer.main()
            else:
                with self.assertRaisesRegex(RuntimeError, "health checks"):
                    installer.main()
        self.assertEqual(restart.call_count, 1 if health else 2)
        for call in restart.call_args_list:
            self.assertEqual(call.args[0], ["systemctl", "restart", "power-control-api.service"])
        backup = next(backups.iterdir())
        self.assertEqual((backup / "api.py").read_bytes(), previous_api)
        if previous_helper is not None:
            self.assertEqual((backup / "http_security.py").read_bytes(), previous_helper)
        self.assertEqual((target / "api.py").read_bytes(), b"VERSION = 1\n" if health else previous_api)
        helper = target / "http_security.py"
        if health:
            self.assertEqual(helper.read_bytes(), b"SAFE = True\n")
        elif previous_helper is None:
            self.assertFalse(helper.exists())
        else:
            self.assertEqual(helper.read_bytes(), previous_helper)

    def test_success_installs_only_the_release_and_restarts_only_api(self):
        self.exercise_install(True, b"SAFE = False\n")

    def test_failed_health_restores_prior_source_and_helper(self):
        self.exercise_install(False, b"SAFE = False\n")

    def test_failed_health_removes_a_new_helper_when_none_existed(self):
        self.exercise_install(False, None)


if __name__ == "__main__":
    unittest.main()
