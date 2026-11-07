"""Offline regression tests; only newly owned Python fixture children run."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock

import run_agents


class BootstrapRedactionTests(unittest.TestCase):
    def test_secret_crossing_bootstrap_tail_cutoff_is_redacted(self):
        secret = 'FAKE-ONLY-prefix-SENSITIVE-SUFFIX'
        with tempfile.TemporaryDirectory(dir=os.environ['TMPDIR']) as directory:
            root = Path(directory)
            for name in ('.hermes/config.yaml', '.hermes/.env', '.codex/auth.json', '.codex/config.toml'):
                path = root/name
                path.parent.mkdir(exist_ok=True)
                path.write_text('{}')
            output = root/'evidence.json'
            from output_limits import Capture
            completed = Capture(1, '', secret + 'x'*2990, 42)
            proxy = types.SimpleNamespace(counts={}, connection_attempts=0)
            dotenv = types.SimpleNamespace(dotenv_values=lambda _: {'AGENTROUTER_API_KEY': secret})
            with contextlib.ExitStack() as stack:
                stack.enter_context(mock.patch.dict(sys.modules, {'dotenv': dotenv}))
                stack.enter_context(mock.patch.object(sys, 'argv', ['fixture', 'hermes', '--approved-agent-tests', '--output', str(output)]))
                stack.enter_context(mock.patch.object(Path, 'home', return_value=root))
                stack.enter_context(mock.patch.object(run_agents.os, 'geteuid', return_value=1000))
                stack.enter_context(mock.patch.object(run_agents, 'runtime_paths', return_value={'deps': str(root)}))
                stack.enter_context(mock.patch.object(run_agents, 'sandbox_command', return_value=['never-launched']))
                stack.enter_context(mock.patch.object(run_agents.tempfile, 'TemporaryDirectory', return_value=contextlib.nullcontext(str(root))))
                stack.enter_context(mock.patch('egress.unix_proxy', return_value=contextlib.nullcontext(proxy)))
                stack.enter_context(mock.patch.object(run_agents, 'bounded_run', return_value=completed))
                stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
                self.assertEqual(run_agents.main(), 1)
            diagnostic = json.loads(output.read_text())['bootstrap_diagnostic']
            self.assertNotIn('SUFFIX', diagnostic)
            self.assertNotIn(secret, diagnostic)
            self.assertLessEqual(len(diagnostic), 3000)


class OutputBoundsTests(unittest.TestCase):
    def test_oversized_capture_is_discarded_and_child_reaped(self):
        import importlib.util
        self.assertIsNotNone(importlib.util.find_spec('output_limits'))
        from output_limits import bounded_run
        for fd in (1, 2):
            with self.subTest(fd=fd):
                result = bounded_run([sys.executable, '-c',
                    f'import os; os.write({fd}, b"x" * 1000000)'], timeout=2, limit=4096)
                self.assertTrue(result.truncated)
                self.assertEqual((result.stdout, result.stderr), ('', ''))
                with self.assertRaises(ChildProcessError):
                    os.waitpid(result.pid, os.WNOHANG)


    def test_file_read_discards_over_limit_content(self):
        import output_limits
        self.assertTrue(callable(getattr(output_limits, 'read_bounded', None)))
        with tempfile.TemporaryDirectory() as td:
            path = Path(td)/'fixture.txt'
            path.write_bytes(b'x' * 100000)
            self.assertEqual(output_limits.read_bounded(path, limit=4096), ('', True))
            path.write_bytes(b'complete')
            self.assertEqual(output_limits.read_bounded(path, limit=4096), ('complete', False))


    def test_file_storage_limit_applies_only_to_fixture_child(self):
        import output_limits
        import resource
        self.assertTrue(callable(getattr(output_limits, 'apply_file_limit', None)))
        original = resource.getrlimit(resource.RLIMIT_FSIZE)
        with tempfile.TemporaryDirectory() as td:
            path = Path(td)/'limited.log'
            result = output_limits.bounded_run([sys.executable, '-c',
                'from output_limits import apply_file_limit; apply_file_limit(4096); '
                'import pathlib,sys; pathlib.Path(sys.argv[1]).write_bytes(b"x"*100000)', str(path)], timeout=2,
                env={'PYTHONPATH': str(Path(__file__).resolve().parent)})
            self.assertNotEqual(result.returncode, 0)
            self.assertLessEqual(path.stat().st_size, 4096)
        self.assertEqual(resource.getrlimit(resource.RLIMIT_FSIZE), original)

    def test_complete_capture_preserves_stdout_and_stderr(self):
        from output_limits import bounded_run
        result = bounded_run([sys.executable, '-c', 'import os; os.write(1,b"ok"); os.write(2,b"warning")'], timeout=2)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, 'ok', 'warning'))
        self.assertFalse(result.truncated or result.timed_out)

    def test_timeout_discards_partial_output_and_kills_pipe_holder(self):
        from output_limits import bounded_run
        with tempfile.TemporaryDirectory() as td:
            path = Path(td)/'child.pid'
            script = ('import os,time,pathlib,sys; child=os.fork(); '
                      'pathlib.Path(sys.argv[1]).write_text(str(child)) if child else None; '
                      'os._exit(0) if child else time.sleep(30)')
            result = bounded_run([sys.executable, '-c', script, str(path)], timeout=0.5)
            self.assertTrue(result.timed_out)
            self.assertEqual((result.stdout, result.stderr), ('', ''))
            with self.assertRaises(ChildProcessError):
                os.waitpid(result.pid, os.WNOHANG)
            child_stat = Path('/proc')/path.read_text()/'stat'
            import time
            for _ in range(100):
                try:
                    state = child_stat.read_text().split()[2]
                except FileNotFoundError:
                    break
                if state == 'Z':
                    break
                time.sleep(0.01)
            else:
                self.fail('owned pipe holder survived SIGKILL')


    def test_checked_output_rejects_failure_without_raw_diagnostics(self):
        import output_limits
        self.assertTrue(callable(getattr(output_limits, 'checked_stdout', None)))
        self.assertEqual(output_limits.checked_stdout([sys.executable, '-c', 'print("ok")'], timeout=2), 'ok\n')
        with self.assertRaises(RuntimeError) as caught:
            output_limits.checked_stdout([sys.executable, '-c',
                'import sys; print("fixture-private"); sys.exit(1)'], timeout=2)
        self.assertNotIn('fixture-private', str(caught.exception))


if __name__ == '__main__':
    unittest.main()
