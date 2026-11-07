"""Launch the real-core test suite without exposing host config or networks."""
from pathlib import Path


def command_for(root: Path, bwrap: Path, hc: Path, uid: int, gid: int) -> list[str]:
    for part in ('home', 'config', 'state', 'run', 'tmp'):
        (root / part).mkdir(mode=0o700)
    command = [str(bwrap), '--unshare-all', '--die-with-parent', '--new-session',
               '--uid', str(uid), '--gid', str(gid), '--cap-drop', 'ALL',
               '--ro-bind', '/usr', '/usr', '--symlink', 'usr/bin', '/bin',
               '--symlink', 'usr/lib', '/lib', '--symlink', 'usr/lib64', '/lib64',
               '--proc', '/proc', '--dev', '/dev', '--bind', str(root), '/work',
               '--ro-bind', str(hc), '/hc',
               '--ro-bind', str(Path(__file__).resolve().parent), '/src', '--clearenv']
    environment = {'PATH': '/:/usr/bin:/bin', 'HOME': '/work/home',
                   'XDG_CONFIG_HOME': '/work/config', 'XDG_STATE_HOME': '/work/state',
                   'XDG_RUNTIME_DIR': '/work/run', 'TMPDIR': '/work/tmp',
                   'HC_SESSION': 'nodus-spike', 'HC_SOCKET': '/work/run/core.sock',
                   'NODUS_SPIKE_SANDBOX': '1'}
    for key, value in environment.items():
        command.extend(['--setenv', key, value])
    return command + ['--chdir', '/work', 'python3', '/src/test_live.py']


def main():
    import argparse
    import json
    import os
    import subprocess
    import tempfile
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bwrap', required=True, type=Path, help='Reviewed bubblewrap executable')
    parser.add_argument('--hc', required=True, type=Path, help='Installed Herdr Core executable (not modified)')
    parser.add_argument('--output', type=Path, help='New JSON evidence file; existing files are not overwritten')
    args = parser.parse_args()
    if os.geteuid() == 0:
        parser.error('Run as an unprivileged user, never root')
    if args.output and args.output.exists():
        parser.error('Evidence output already exists')
    for binary in (args.bwrap, args.hc):
        if not binary.is_file() or not os.access(binary, os.X_OK):
            parser.error('Both executable paths must exist')
    scratch = Path(os.environ.get('TMPDIR', str(Path.home() / '.hermes/cache/scratch')))
    scratch.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='nodus-herdr-', dir=scratch) as directory:
        root = Path(directory)
        command = command_for(root, args.bwrap.resolve(), args.hc.resolve(), os.getuid(), os.getgid())
        try:
            result = subprocess.run(command, timeout=120, check=False)
        except subprocess.TimeoutExpired:
            # Bubblewrap PID namespace and die-with-parent remove only this test's processes.
            return 124
        evidence_file = root / 'evidence.json'
        if evidence_file.exists():
            evidence = json.loads(evidence_file.read_text())
            if args.output:
                with args.output.open('x') as target:
                    json.dump(evidence, target, indent=2)
                    target.write('\n')
            else:
                print(json.dumps(evidence, indent=2))
        return result.returncode


if __name__ == '__main__':
    raise SystemExit(main())
