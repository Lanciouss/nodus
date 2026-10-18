import importlib.util
import os
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('setup_terminal', Path(__file__).with_name('setup-terminal-server.py'))
setup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup)

class SetupTests(TestCase):
    def test_refuses_root_as_the_terminal_user(self):
        with patch.object(os, 'geteuid', return_value=0), patch.dict(os.environ, {'SUDO_USER': 'root'}), patch.object(setup.subprocess, 'run') as run:
            with self.assertRaises(SystemExit): setup.main()
            run.assert_not_called()

    def test_preserves_existing_configuration(self):
        with patch.object(os, 'geteuid', return_value=0), patch.dict(os.environ, {'SUDO_USER': 'test-user'}), patch.object(setup.pwd, 'getpwnam'), patch.object(Path, 'exists', return_value=True), patch.object(setup.subprocess, 'run') as run:
            with self.assertRaises(SystemExit): setup.main()
            run.assert_not_called()
