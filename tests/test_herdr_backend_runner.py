"""Offline checks for the isolated real-core acceptance launcher."""
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class RunnerTests(unittest.TestCase):
    def runner(self):
        path = ROOT / 'tests' / 'herdr_backend' / 'run.py'
        self.assertTrue(path.is_file(), 'isolated backend runner is missing')
        spec = importlib.util.spec_from_file_location('backend_runner', path)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_command_uses_fresh_namespace_and_readonly_backend(self):
        module = self.runner()
        with tempfile.TemporaryDirectory() as directory:
            command = module.command_for(Path(directory), Path('/reviewed/bwrap'),
                                         Path('/reviewed/hc'), 1000, 1000)
            self.assertIn('--unshare-all', command)
            self.assertIn('--clearenv', command)
            self.assertIn('--die-with-parent', command)
            self.assertIn('--cap-drop', command)
            self.assertIn('/backend', command)
            self.assertEqual(command[-1], '/probe/probe.py')
            self.assertNotIn('/run/user/1000/herdr-core/default.sock', command)
            self.assertNotIn('/home/your-user/.hermes/.env', command)

    def test_existing_evidence_refused_before_execution(self):
        module = self.runner()
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'result.json'
            output.write_text('untouched')
            with patch.object(module.subprocess, 'run') as run:
                self.assertEqual(module.main(['--bwrap', '/unused', '--hc', '/unused',
                                              '--output', str(output)]), 2)
            run.assert_not_called()
            self.assertEqual(output.read_text(), 'untouched')

    def test_oversized_and_invalid_evidence_are_rejected(self):
        module = self.runner()
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'result.json'
            output.write_bytes(b'x' * (module.MAX_EVIDENCE + 1))
            with self.assertRaises(ValueError):
                module.read_evidence(output)
            output.write_text('{"success":true}')
            with self.assertRaises(ValueError):
                module.read_evidence(output)


if __name__ == '__main__':
    unittest.main()
