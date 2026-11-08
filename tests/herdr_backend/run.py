"""Run credential-free backend acceptance only in disposable Linux isolation.

Never call host hc schema; even schema introspection can autostart default core.
This launcher has no default binary/socket and refuses to overwrite evidence.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
MAX_EVIDENCE = 65536


def command_for(root, bwrap, hc, uid, gid):
    source = ROOT / 'spikes/001-herdr-readonly/run_sandbox.py'
    spec = importlib.util.spec_from_file_location('reviewed_sandbox', source)
    assert spec is not None and spec.loader is not None
    launcher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(launcher)
    command = launcher.command_for(root, bwrap, hc, uid, gid)
    index = command.index('--clearenv')
    command[index:index] = ['--ro-bind', str(ROOT / 'backend'), '/backend',
                            '--ro-bind', str(Path(__file__).resolve().parent), '/probe']
    index = command.index('--chdir')
    command[index:index] = ['--setenv', 'PYTHONPATH', '/backend',
                            '--setenv', 'PYTHONDONTWRITEBYTECODE', '1']
    command[-1] = '/probe/probe.py'
    return command


def read_evidence(path):
    with path.open('rb') as source:
        raw = source.read(MAX_EVIDENCE + 1)
    if len(raw) > MAX_EVIDENCE:
        raise ValueError('oversized evidence')
    evidence = json.loads(raw)
    if (type(evidence) is not dict or evidence.get('kind') != 'isolated-backend-acceptance'
            or type(evidence.get('checks')) is not dict):
        raise ValueError('invalid evidence')
    return evidence


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bwrap', required=True, type=Path)
    parser.add_argument('--hc', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args(argv)
    if os.geteuid() == 0 or args.output.exists():
        print('Refusing root caller or existing evidence file.', file=sys.stderr)
        return 2
    if not all(p.is_file() and os.access(p, os.X_OK) for p in (args.bwrap, args.hc)):
        print('Reviewed executable paths required.', file=sys.stderr)
        return 2
    scratch = os.environ.get('TMPDIR', str(Path.home() / '.hermes/cache/scratch'))
    with tempfile.TemporaryDirectory(prefix='nodus-backend-', dir=scratch) as directory:
        command = command_for(Path(directory), args.bwrap.resolve(), args.hc.resolve(),
                              os.getuid(), os.getgid())
        try:
            # Output is inherited, not buffered. Namespace init owns every test child.
            result = subprocess.run(command, stdin=subprocess.DEVNULL, timeout=120, check=False)
        except subprocess.TimeoutExpired:
            print('Isolated backend check timed out.', file=sys.stderr)
            return 124
        try:
            evidence = read_evidence(Path(directory) / 'evidence.json')
            evidence['test_exit_code'] = result.returncode
            with args.output.open('x') as output:
                json.dump(evidence, output, indent=2)
                output.write('\n')
        except (OSError, ValueError):
            print('Isolated evidence unavailable or invalid.', file=sys.stderr)
            return 1
        return result.returncode


if __name__ == '__main__':
    raise SystemExit(main())
