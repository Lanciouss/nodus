"""Explicitly approved, disposable agent probes; not a production service."""
from pathlib import Path
from typing import Any
import json
import os
import sys
import tempfile
from output_limits import bounded_run, checked_stdout, read_bounded, JSON_LIMIT


def sandbox_command(root, runtime, fds, mode, uid, gid):
    source = runtime['source']
    cmd = [runtime['bwrap'], '--unshare-all', '--die-with-parent', '--new-session',
           '--uid', str(uid), '--gid', str(gid), '--cap-drop', 'ALL',
           '--ro-bind', '/usr', '/usr', '--symlink', 'usr/bin', '/bin',
           '--symlink', 'usr/lib', '/lib', '--symlink', 'usr/lib64', '/lib64',
           '--proc', '/proc', '--dev', '/dev', '--bind', str(root), '/work',
           '--tmpfs', '/work/private', '--dir', '/work/private/home',
           '--dir', '/work/private/hermes', '--dir', '/work/private/codex',
           '--ro-bind', runtime['hc'], '/hc', '--ro-bind', runtime['codex'], '/codex',
           '--ro-bind', runtime['python_root'], runtime['python_root'],
           '--ro-bind', runtime['install'], runtime['install'],
           '--ro-bind', source, source,
           *(['--ro-bind', '/dev/null', source + '/.env'] if Path(source + '/.env').exists() else []),
           '--tmpfs', source + '/.git', '--tmpfs', source + '/.hermes',
           '--ro-bind', '/etc/ssl/certs', '/etc/ssl/certs',
           '--ro-bind', str(Path(__file__).resolve().parent), '/src',
           '--dir', '/run', '--ro-bind', str(root / 'egress.sock'), '/run/egress.sock',
           '--ro-bind-data', str(fds[0]), '/work/private/credentials',
           '--ro-bind-data', str(fds[1]), '/work/private/codex/auth.json', '--clearenv']
    env = {'PATH': '/:/usr/bin:/bin', 'HOME': '/work/private/home',
           'HERMES_HOME': '/work/private/hermes', 'CODEX_HOME': '/work/private/codex',
           'XDG_CONFIG_HOME': '/work/private/config', 'XDG_STATE_HOME': '/work/private/state',
           'XDG_RUNTIME_DIR': '/work/private/run', 'TMPDIR': '/work/private/tmp',
           'HC_SESSION': 'nodus-authorized-probe', 'HC_SOCKET': '/work/private/run/core.sock',
           'HERMES_DISABLE_LAZY_INSTALLS': '1', 'PYTHONDONTWRITEBYTECODE': '1',
           'NODUS_AGENT_SANDBOX': '1', 'LANG': 'C.UTF-8', 'TERM': 'xterm-256color'}
    for key, value in env.items():
        cmd += ['--setenv', key, value]
    return cmd + ['--chdir', '/work/private', 'python3', '/src/inside.py', mode]


def runtime_paths():
    home = Path.home()
    command = json.loads(checked_stdout(['hermes', '--print-runtime-command'], timeout=15))
    introspect = command.copy()
    introspect[-1] = introspect[-1].split('runpy.run_module')[0] + 'import json; print(json.dumps(sys.path))'
    paths = json.loads(checked_stdout(introspect, timeout=15))
    deps = next(Path(p) for p in paths if p.endswith('/site-packages'))
    install = next(p for p in deps.parents if p.parent.name == 'installs')
    return {'bwrap': str(home / '.hermes/cache/scratch/nodus-isolation/package/usr/bin/bwrap'),
            'hc': str((home / '.local/bin/hc').resolve()),
            'codex': str((home / '.local/bin/codex').resolve()),
            'python_root': str(Path(command[0]).parent.parent),
            'source': str(home / '.hermes/hermes-agent'), 'install': str(install),
            'hermes_command': [str(deps.parents[2]/'bin/python'), *command[1:]], 'deps': str(deps)}


def sanitize_result(value: Any, secrets: list[str]) -> Any:
    if isinstance(value, str):
        for secret in secrets:
            if secret:
                value = value.replace(secret, '[redacted]')
        return value
    if isinstance(value, dict):
        return {sanitize_result(k, secrets): sanitize_result(v, secrets) for k, v in value.items()}
    if isinstance(value, list):
        return [sanitize_result(v, secrets) for v in value]
    return value


def main():
    import argparse
    import hashlib
    from egress import unix_proxy
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['preflight', 'codex', 'hermes', 'offline-hermes', 'offline-codex', 'codex-catalog'])
    parser.add_argument('--approved-agent-tests', action='store_true')
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    if os.geteuid() == 0 or args.output.exists():
        parser.error('Non-root and a new output path required')
    if args.mode in ('codex', 'hermes', 'codex-catalog') and not args.approved_agent_tests:
        parser.error('Credentialed inference requires explicit owner approval')
    if args.mode in ('offline-hermes', 'offline-codex'):
        import egress
        egress.ALLOWED = frozenset()  # no outbound network or provider calls
    runtime = runtime_paths()
    protected = [Path.home()/p for p in ('.hermes/config.yaml', '.hermes/.env', '.codex/auth.json', '.codex/config.toml')]
    before = [hashlib.sha256(p.read_bytes()).digest() for p in protected]
    secrets = []
    credentials, auth = {}, {}
    if args.mode == 'hermes':
        sys.path.insert(0, runtime['deps'])
        from dotenv import dotenv_values
        key = dotenv_values(protected[1]).get('AGENTROUTER_API_KEY')
        if not key:
            raise SystemExit('Required AgentRouter credential is missing')
        credentials = {'AGENTROUTER_API_KEY': key}
        secrets.append(key)
    elif args.mode in ('codex', 'codex-catalog'):
        auth = json.loads(protected[2].read_text())
        # Do not grant this disposable probe the ability to rotate live refresh credentials.
        auth['tokens']['refresh_token'] = ''
        secrets += [v for v in auth['tokens'].values() if isinstance(v, str) and v]
    fds = []
    try:
        for name, data in [('probe-key', credentials), ('probe-auth', auth)]:
            fd = os.memfd_create(name, os.MFD_CLOEXEC)
            fds.append(fd)
            raw = json.dumps(data).encode()
            assert os.write(fd, raw) == len(raw)
            os.lseek(fd, 0, os.SEEK_SET)
        with tempfile.TemporaryDirectory(prefix='nodus-agents-', dir=os.environ['TMPDIR']) as directory:
            root = Path(directory)
            (root/'runtime.json').write_text(json.dumps(runtime))
            with unix_proxy(str(root/'egress.sock')) as proxy:
                cmd = sandbox_command(root, runtime, fds, args.mode, os.getuid(), os.getgid())
                p = bounded_run(cmd, pass_fds=fds, timeout=100)
                result: dict = {'result': 'sandbox-error'}
                if p.timed_out or p.truncated:
                    result['result'] = 'sandbox-timeout' if p.timed_out else 'sandbox-output-limit'
                elif (root/'result.json').exists():
                    text, truncated = read_bounded(root/'result.json', limit=JSON_LIMIT)
                    try:
                        result = json.loads(text)
                    except ValueError:
                        result = {'result': 'invalid-sandbox-result'}
                    result['result_file_truncated'] = truncated
                result['sandbox_exit'] = p.returncode
                result['bootstrap_output_truncated'] = p.truncated
                result['bootstrap_timed_out'] = p.timed_out
                if p.returncode or p.truncated or p.timed_out:
                    result['bootstrap_diagnostic'] = ('[omitted: incomplete capture]' if p.truncated or p.timed_out
                        else sanitize_result(p.stdout+p.stderr, secrets)[-3000:])
                result['egress_connections'] = dict(proxy.counts)
                result['egress_connection_attempts'] = proxy.connection_attempts
            result['mode'] = args.mode
            result['live_config_and_auth_unchanged'] = before == [hashlib.sha256(p.read_bytes()).digest() for p in protected]
            result = sanitize_result(result, secrets)
            with args.output.open('x') as out:
                json.dump(result, out, indent=2)
                out.write('\n')
            print(json.dumps(result, indent=2))
            if p.timed_out:
                return 124
            if p.truncated or result.get('result') in ('invalid-sandbox-result', 'sandbox-error'):
                return p.returncode or 125
            return p.returncode
    finally:
        for fd in fds:
            os.close(fd)


if __name__ == '__main__':
    raise SystemExit(main())
