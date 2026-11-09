"""Exercise the real release archive without importing the source checkout."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('package_release', ROOT / 'scripts/package-release.py')
assert spec is not None and spec.loader is not None
packager = importlib.util.module_from_spec(spec)
spec.loader.exec_module(packager)

# Runs with -I, a disposable HOME/cwd and only the extracted archive on sys.path.
SMOKE = r"""
import importlib, json, pathlib, secrets, sys, threading
from urllib.request import Request, urlopen
from urllib.error import HTTPError
stage = pathlib.Path(sys.argv[1])
sys.path.insert(0, str(stage))
import api
from owner_accounts import account_request
state = api.ApiState(pathlib.Path('state.json'))
config = {'schemaVersion': 1, 'devices': [], 'connections': []}
presentation = {'themeName': 'obsidian', 'contrast': 'low', 'reduceMotion': False, 'fluidBackground': True}
session = account_request(state, '/v1/account/setup', 'POST', {
    'username': 'PackageOwner', 'password': secrets.token_urlsafe(24),
    'deviceName': 'archive test', 'code': state.issue_pair_code(),
    'configuration': config, 'presentation': presentation}, '')
server = api.ApiServer(('127.0.0.1', 0), object(), state)
thread = threading.Thread(target=server.serve_forever, daemon=True)
thread.start()
try:
    for path in ['/v1/health', '/v1/agent-hub', '/v1/ai-connections']:
        request = Request(f'http://127.0.0.1:{server.server_port}' + path,
                          headers={'Authorization': 'Bearer ' + session['token']})
        with urlopen(request, timeout=3) as response:
            value = json.load(response)
        if path == '/v1/ai-connections':
            assert value['enabled'] is False and value['connections'] == [], value
        if path == '/v1/agent-hub':
            assert 'disabled' in json.dumps(value), value
    for name in ('legacy_v4', 'terminal_gateway', 'agent_hub', 'ai_connection_policy',
                 'ai_connection_service', 'ai_connections_http', 'hermes_gateway_probe', 'ai_review_queue'):
        module = importlib.import_module(name)
        assert pathlib.Path(module.__file__).parent == stage, module.__file__
finally:
    server.shutdown(); server.server_close(); thread.join()
print('archive imports and default-off endpoints OK')
"""

class BackendPackageTests(unittest.TestCase):
    def setUp(self):
        previous = os.umask(0o022)
        self.addCleanup(os.umask, previous)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def build(self, backend_only=False):
        dist = self.root / 'dist'
        if not backend_only:
            dist.mkdir()
            for name in ('index.html', 'manifest.json', 'power-control-icon.png'):
                (dist / name).write_bytes(b'fixture asset')
        command = [sys.executable, str(ROOT / 'scripts/package-release.py'),
                   '--version', '9.8.7', '--output', str(self.root / 'output')]
        command += ['--backend-only'] if backend_only else ['--dist', str(dist)]
        result = subprocess.run(command, capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        archive = Path(result.stdout.strip())
        with tarfile.open(archive) as handle:
            handle.extractall(self.root / 'unpacked', filter='data')
        return self.root / 'unpacked/nodus-9.8.7'

    def smoke(self, stage):
        home = self.root / 'home'; home.mkdir()
        result = subprocess.run([sys.executable, '-I', '-B', '-c', SMOKE, str(stage)],
            cwd=home, env={'HOME': str(home), 'TMPDIR': str(home), 'PATH': os.defpath},
            capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('default-off endpoints OK', result.stdout)

    def test_full_archive_runtime_import_closure(self):
        stage = self.build()
        self.smoke(stage)
        manifest = json.loads((stage / 'release.json').read_text())
        self.assertEqual(set(manifest), {'version', 'files', 'supportedInstalled'})
        self.assertEqual((stage / 'dist/index.html').read_bytes(), b'fixture asset')
        self.assertTrue((self.root / 'output/nodus-controller-9.8.7-linux.tar.gz').is_file())
        names = {p.name for p in stage.glob('*.py')}
        self.assertEqual(names, set(packager.SUPPORTED) | {'install.py'})
        self.assertFalse(any(name.startswith(('test_', 'setup-')) for name in names))

    def test_backend_only_archive_needs_no_web_export_and_runs(self):
        stage = self.build(backend_only=True)
        self.assertFalse((stage / 'dist').exists())
        manifest = json.loads((stage / 'release.json').read_text())
        self.assertEqual(manifest['mode'], 'backend-only')
        self.assertEqual(set(manifest['files']), set(packager.SUPPORTED))
        self.assertTrue(all(not p.name.startswith('test_') for p in stage.iterdir()))
        spec = importlib.util.spec_from_file_location('archive_install', stage / 'install.py')
        assert spec is not None and spec.loader is not None
        install = importlib.util.module_from_spec(spec); spec.loader.exec_module(install)
        checked, payload = install.verify(stage, {os.getuid()})
        self.assertEqual(checked, manifest)
        self.assertEqual(set(payload), set(packager.SUPPORTED))
        self.smoke(stage)

if __name__ == '__main__':
    unittest.main()
