#!/usr/bin/env python3
"""Package a reviewed controller upgrade, optionally with an exported web app."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SUPPORTED = {
    'api.py': ['ca9beac92f20f82cf471386b1de8d200784a416ae2feef04e7bd553013c419ce',
               'd85d5e1db5d0e562278c59e47e00d67879448e1ec9ce09e293c42de071cf8cfa',
               '97384c8893177650765c3e4c8f0d73763f26a8dbc188ccf6045451ba9bb71005',
               '2e1a16148d335a222727a403ca5f7099ae5365843a3d1f8a55c3220fcb40b173'],
    'owner_accounts.py': ['8fe808fecc5ec689f7a8f8dbfe23930ec3b48a6f25e5cee5bb2176c22412c23d'],
    'http_security.py': ['f361e09b946c8611cab8a359417e0cf40c171e03d277443bdbf7c6c1977771cb'],
    'legacy_v4.py': ['68d77a2eeadf47dba069f83cd1097598eae25d2f7c41db440fdc6bb5f9f21bff'],
    'terminal_gateway.py': ['4fc5c66dbbb2fa5a8d2e65ecf263e096d4d6f8a5aea9f5abb2113322bdf7c016'],
    # Explicit API runtime closure. Worker/setup/test scripts are not deployed here.
    'agent_hub.py': [],
    'ai_connection_policy.py': [],
    'ai_connection_service.py': [],
    'ai_connections_http.py': [],
    'hermes_gateway_probe.py': [],
    'ai_review_queue.py': [],
}


def package(dist, output, version, *, backend_only=False):
    if not re.fullmatch(r'\d+\.\d+\.\d+(?:-[a-z0-9.-]+)?', version):
        raise ValueError('Use a semantic release version')
    if backend_only and dist is not None:
        raise ValueError('Backend-only releases cannot include a web export')
    if not backend_only:
        if dist is None:
            raise ValueError('Full releases require --dist')
        for name in ['index.html', 'manifest.json', 'power-control-icon.png']:
            if not (dist / name).is_file():
                raise ValueError('Missing web export file: ' + name)
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='nodus-package-') as temporary:
        stage = Path(temporary) / ('nodus-' + version)
        stage.mkdir(mode=0o700)
        if not backend_only:
            assert dist is not None
            for source in dist.rglob('*'):
                if source.is_symlink():
                    raise ValueError('Web export contains a symlink')
            shutil.copytree(dist, stage / 'dist')
            (stage / 'dist/release.json').write_text(json.dumps({'name': 'Nodus', 'version': version}) + '\n')
        for name in SUPPORTED:
            shutil.copyfile(ROOT / 'backend' / name, stage / name)
        shutil.copyfile(ROOT / 'release/install.py', stage / 'install.py')
        shutil.copyfile(ROOT / 'release/README.md', stage / 'README.md')
        files = {str(path.relative_to(stage)): hashlib.sha256(path.read_bytes()).hexdigest()
                 for path in sorted(stage.rglob('*')) if path.is_file() and (path.parent == stage and path.name in SUPPORTED or 'dist' in path.relative_to(stage).parts[:1])}
        manifest = {'version': version, 'files': files, 'supportedInstalled': SUPPORTED}
        if backend_only:
            manifest['mode'] = 'backend-only'
        (stage / 'release.json').write_text(json.dumps(manifest, indent=2) + '\n')
        for path in stage.rglob('*'):
            path.chmod(0o755 if path.is_dir() else 0o644)
        kind = 'backend' if backend_only else 'controller'
        archive = output / f'nodus-{kind}-{version}-linux.tar.gz'
        with tarfile.open(archive, 'w:gz') as tar:
            tar.add(stage, arcname=stage.name)
        checksum = hashlib.sha256(archive.read_bytes()).hexdigest()
        (output / (archive.name + '.sha256')).write_text(checksum + '  ' + archive.name + '\n')
        print(archive)
        return archive


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--dist', type=Path)
    source.add_argument('--backend-only', action='store_true')
    parser.add_argument('--output', type=Path, default=ROOT / 'builds/releases')
    parser.add_argument('--version', default='1.0.0')
    args = parser.parse_args()
    package(args.dist, args.output, args.version, backend_only=args.backend_only)
