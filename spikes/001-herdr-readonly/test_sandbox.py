"""Safety checks for the host-side disposable test launcher."""
import tempfile
from pathlib import Path
import unittest
try:
    import run_sandbox
except ModuleNotFoundError:
    run_sandbox = None


class SandboxCommand(unittest.TestCase):
    def test_command_hides_host_home_and_network_and_uses_fresh_state(self):
        self.assertIsNotNone(run_sandbox, 'sandbox launcher is not implemented')
        assert run_sandbox is not None
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            command = run_sandbox.command_for(root, Path('/usr/bin/bwrap'), Path('/opt/hc'), 1000, 1000)
            self.assertIn('--unshare-all', command)
            self.assertIn('--die-with-parent', command)
            self.assertIn('--clearenv', command)
            self.assertIn('--cap-drop', command)
            self.assertNotIn(str(Path.home()), command)
            self.assertEqual(command[command.index('--uid') + 1], '1000')
            self.assertIn('/work/run/core.sock', command)
            self.assertEqual(command[-2:], ['python3', '/src/test_live.py'])
            for part in ('home', 'config', 'state', 'run', 'tmp'):
                self.assertEqual((root / part).stat().st_mode & 0o777, 0o700)


    def test_cli_describes_explicit_binary_paths(self):
        import subprocess
        import sys
        result = subprocess.run([sys.executable, str(Path(__file__).with_name('run_sandbox.py')), '--help'],
                                capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0)
        self.assertIn('--bwrap', result.stdout)
        self.assertIn('--hc', result.stdout)


if __name__ == '__main__':
    unittest.main()
