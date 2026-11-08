"""Disposable bundle tests; never invoke an installer or a host service."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/package-agent-hub.py'
PAYLOADS = {
    'install.py': 'backend/agent_hub_install.py',
    'controller/api.py': 'backend/api.py',
    'controller/agent_hub.py': 'backend/agent_hub.py',
    'worker/agent_hub.py': 'backend/agent_hub.py',
    'worker/agent_hub_worker.py': 'backend/agent_hub_worker.py',
    'worker/herdr_readonly.py': 'backend/herdr_readonly.py',
    'nodus-agent-hub-worker.service': 'backend/nodus-agent-hub-worker.service',
}


class PackageTests(unittest.TestCase):
    def test_builds_real_separated_bundle_with_manifest(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / 'bundle'
            result = subprocess.run([sys.executable, '-B', str(SCRIPT), '--output', str(output),
                                     '--version', 'fixture-v1'], capture_output=True, text=True,
                                    timeout=15, env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
            self.assertEqual(result.returncode, 0, result.stderr)
            raw = (output / 'manifest.json').read_bytes()
            manifest = json.loads(raw)
            self.assertEqual(manifest['format'], 1)
            self.assertEqual(manifest['version'], 'fixture-v1')
            self.assertEqual(set(manifest['files']), set(PAYLOADS))
            self.assertEqual({str(p.relative_to(output)) for p in output.rglob('*') if p.is_file()},
                             set(PAYLOADS) | {'manifest.json'})
            for name, source in PAYLOADS.items():
                actual = (output / name).read_bytes()
                self.assertEqual(actual, (ROOT / source).read_bytes())
                self.assertEqual(hashlib.sha256(actual).hexdigest(), manifest['files'][name])
            self.assertIn(hashlib.sha256(raw).hexdigest(), result.stdout)
            help_result = subprocess.run([sys.executable, '-I', '-B', str(output / 'install.py'), '--help'],
                capture_output=True, text=True, timeout=5)
            self.assertEqual(help_result.returncode, 0)
            self.assertIn('--manifest-sha256', help_result.stdout)
            self.assertIn('--apply', help_result.stdout)

    def test_package_refuses_reserved_selector_name_as_a_version(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / 'bundle'
            result = subprocess.run([sys.executable, '-B', str(SCRIPT), '--output', str(output),
                '--version', 'current'], capture_output=True, timeout=10)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(output.exists())

    def test_package_refuses_existing_output_or_invalid_version(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / 'bundle'; output.mkdir()
            sentinel = output / 'keep'; sentinel.write_text('unchanged')
            for version in ('fixture-v1', '../escape'):
                result = subprocess.run([sys.executable, '-B', str(SCRIPT), '--output', str(output),
                    '--version', version], capture_output=True, timeout=10)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(sentinel.read_text(), 'unchanged')


if __name__ == '__main__':
    unittest.main()
