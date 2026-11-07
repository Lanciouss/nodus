"""No credentials, models, or network access in these tests."""
import importlib.util
from pathlib import Path
import unittest

class LauncherTests(unittest.TestCase):
    def test_command_keeps_credentials_off_argv_and_host_home_hidden(self):
        p = Path(__file__).with_name('run_agents.py')
        self.assertTrue(p.exists(), 'agent launcher not implemented')
        spec = importlib.util.spec_from_file_location('smoke_launcher', p)
        assert spec is not None and spec.loader is not None
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        runtime = {'bwrap': '/reviewed/bwrap', 'hc': '/reviewed/hc',
                   'codex': '/reviewed/codex', 'python_root': '/runtime/python',
                   'source': '/runtime/hermes-agent', 'install': '/runtime/install'}
        cmd = mod.sandbox_command(Path('/scratch/isolated'), runtime, (10, 11), 'preflight', 1000, 1000)
        self.assertIn('--unshare-all', cmd)
        self.assertIn('--clearenv', cmd)
        self.assertIn('--cap-drop', cmd)
        self.assertEqual(cmd.count('--ro-bind-data'), 2)
        self.assertIn('/work/private/credentials', cmd)
        self.assertIn('/work/private/codex/auth.json', cmd)
        self.assertNotIn('--share-net', cmd)
        self.assertNotIn('--unshare-user-try', cmd)
        self.assertIn('HERMES_DISABLE_LAZY_INSTALLS', cmd)
        self.assertEqual(cmd[-2:], ['/src/inside.py', 'preflight'])
        pairs = [(cmd[i+1], cmd[i+2]) for i,v in enumerate(cmd) if v in ('--bind','--ro-bind')]
        self.assertNotIn(('/home', '/home'), pairs)
        self.assertNotIn(('/', '/'), pairs)
        self.assertNotIn(('/etc', '/etc'), pairs)
        self.assertIn('--tmpfs', cmd)

    def test_diagnostic_redaction_covers_nested_results(self):
        import run_agents
        self.assertTrue(callable(getattr(run_agents, 'sanitize_result', None)))
        data = {'error': 'sample-token-value', 'nested': [{'message': 'x sample-token-value y'}]}
        clean = run_agents.sanitize_result(data, ['sample-token-value', ''])
        self.assertEqual(clean, {'error': '[redacted]', 'nested': [{'message': 'x [redacted] y'}]})
        self.assertEqual(data['error'], 'sample-token-value')

    def test_catalog_diagnostic_cannot_launch_inference(self):
        import inside
        self.assertTrue(callable(getattr(inside, 'catalog_command', None)))
        self.assertEqual(inside.catalog_command(), ['/codex', '--enable', 'respect_system_proxy', 'debug', 'models'])

    def test_offline_log_capture_is_bounded_and_ignores_links(self):
        import inside
        import tempfile
        self.assertTrue(callable(getattr(inside, 'offline_logs', None)))
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / 'gateway.log').write_bytes(b'a' * 10000)
            (root / 'outside').mkdir()
            (root / 'linked.log').symlink_to(root / 'gateway.log')
            logs = inside.offline_logs(root)
            self.assertEqual(logs, {'gateway.log': 'a' * 3000})

    def test_codex_diagnostic_uses_only_fixed_scratch_child_read(self):
        import inside
        from unittest.mock import patch
        self.assertTrue(callable(getattr(inside, 'codex_diagnostic', None)))
        with patch.object(inside, 'hc', return_value={'text': 'x' * 10000}) as call:
            diagnostic = inside.codex_diagnostic('t-test')
        call.assert_called_once_with('read', 't-test', '--lines', '12')
        self.assertLessEqual(len(diagnostic), 4000)

if __name__ == '__main__':
    unittest.main()
