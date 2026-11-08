#!/usr/bin/env python3
"""Build the optional backend-only directory bundle. Never install or run it."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile

BASELINE_API = '3d03aadb98258d2ee623a2061f1102d698c819bbbe578a5e91ee93dd27a78041'
PAYLOADS = {
    'install.py': 'backend/agent_hub_install.py',
    'controller/api.py': 'backend/api.py',
    'controller/agent_hub.py': 'backend/agent_hub.py',
    'worker/agent_hub.py': 'backend/agent_hub.py',
    'worker/agent_hub_worker.py': 'backend/agent_hub_worker.py',
    'worker/herdr_readonly.py': 'backend/herdr_readonly.py',
    'nodus-agent-hub-worker.service': 'backend/nodus-agent-hub-worker.service',
}


def build(source, output, version):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', version) or version.lower() == 'current':
        raise ValueError('Invalid version.')
    if output.exists() or output.is_symlink():
        raise ValueError('Output already exists.')
    temporary = Path(tempfile.mkdtemp(prefix='.agent-hub-build-', dir=output.parent))
    try:
        hashes = {}
        for name, relative in PAYLOADS.items():
            path = source / relative
            if not stat.S_ISREG(path.lstat().st_mode) or path.is_symlink():
                raise ValueError('Payload must be a regular source file.')
            data = path.read_bytes()
            target = temporary / name
            target.parent.mkdir(exist_ok=True)
            target.write_bytes(data)
            target.chmod(0o644)
            hashes[name] = hashlib.sha256(data).hexdigest()
        manifest = {'format': 1, 'version': version, 'baselineApiSha256': BASELINE_API,
                    'files': hashes}
        raw = (json.dumps(manifest, sort_keys=True, indent=2) + '\n').encode()
        (temporary / 'manifest.json').write_bytes(raw)
        (temporary / 'manifest.json').chmod(0o644)
        os.rename(temporary, output)
        return hashlib.sha256(raw).hexdigest()
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--version', required=True)
    args = parser.parse_args()
    try:
        digest = build(Path(__file__).resolve().parents[1], args.output, args.version)
    except (OSError, ValueError) as error:
        parser.exit(1, f'Bundle refused: {error}\n')
    print(f'{digest}  manifest.json')
    print('Backend bundle only; no installation, activation, config or web assets.')


if __name__ == '__main__':
    main()
