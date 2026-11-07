"""Code run only inside the namespace; all model output stays in tmpfs."""
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
from output_limits import bounded_run, checked_stdout, read_bounded, apply_file_limit, JSON_LIMIT

PRIVATE = Path('/work/private')


def publish_json(path, result):
    """Expose only a complete, closed JSON file to polling readers."""
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent,
                                         prefix=path.name + '.', delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(result, stream)
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def hc(*args):
    return json.loads(checked_stdout(['/hc', '--json', *args], timeout=4))


def catalog_command():
    return ['/codex', '--enable', 'respect_system_proxy', 'debug', 'models']


def codex_diagnostic(child_id, secrets=()):
    from run_agents import sanitize_result
    text = json.dumps(hc('read', child_id, '--lines', '12'))
    return sanitize_result(text, list(secrets))[-4000:]


def offline_logs(root, truncation=None):
    logs = {}
    if root.is_dir():
        for path in sorted(root.glob('*.log'))[:6]:
            if path.is_file() and not path.is_symlink():
                with path.open('rb') as stream:
                    size = os.fstat(stream.fileno()).st_size
                    stream.seek(max(0, size - 3000))
                    logs[path.name] = stream.read(3000).decode('utf-8', 'replace')
                    if truncation is not None:
                        truncation[path.name] = size > 3000
    return logs


def hermes_command(*args):
    cmd = json.loads(Path('/work/runtime.json').read_text())['hermes_command']
    if os.environ.get('NODUS_OFFLINE_DIAGNOSTIC'):
        cmd[-1] = 'import faulthandler; faulthandler.dump_traceback_later(10); ' + cmd[-1]
    return cmd + list(args)


def parent():
    for line in sys.stdin:
        if line.strip() in ('NODUS_CODEX_OK', 'NODUS_HERMES_OK'):
            (PRIVATE/'receipt.json').write_text(json.dumps({'received': line.strip()}))
            time.sleep(65)
            break


def worker(mode, parent_id):
    expected = 'NODUS_CODEX_OK' if mode == 'codex' else 'NODUS_HERMES_OK'
    prompt = 'A bounded integration smoke test. Do not use tools or inspect any files. Reply with exactly ' + expected
    result: dict = {'expected_response': False, 'timed_out': False}
    env = os.environ.copy()
    if mode == 'codex':
        cmd = ['/codex', 'exec', '--ignore-user-config', '--ignore-rules', '--ephemeral',
               '--skip-git-repo-check', '--sandbox', 'read-only', '--enable', 'psp',
               '--enable', 'respect_system_proxy', '--color', 'never',
               '--output-last-message', str(PRIVATE/'last-message.txt')]
        for feature in ('multi_agent', 'shell_tool', 'unified_exec', 'plugins', 'apps',
                        'browser_use', 'computer_use', 'hooks', 'unbounded_connection_retries'):
            cmd += ['--disable', feature]
        cmd.append(prompt)

    else:
        env.update(json.loads((PRIVATE/'credentials').read_text()))
        if os.environ.get('NODUS_OFFLINE_DIAGNOSTIC'):
            env['AGENTROUTER_API_KEY'] = 'offline-placeholder-not-a-credential'
        cmd = hermes_command('chat', '--oneshot', '--quiet', '--ignore-rules',
                             '--provider', 'agentrouter', '--model', 'gpt-6-astra',
                             '--toolsets', 'terminal', '--max-turns', '2', '--run-budget', '55',
                             '--source', 'tool', '--query', prompt)
    started = time.monotonic()
    timeout = 20 if os.environ.get('NODUS_OFFLINE_DIAGNOSTIC') else 55
    if mode == 'codex':
        # Keep the hc PTY for native PSP; regular-file growth is rlimit-bounded.
        proc = subprocess.Popen(cmd, env=env, start_new_session=True)
        result['cli_pid'] = proc.pid
        try:
            result['exit_code'] = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            result['timed_out'] = True
            os.killpg(proc.pid, signal.SIGKILL)
            result['exit_code'] = proc.wait(timeout=2)
        final = PRIVATE/'last-message.txt'
        text, truncated = read_bounded(final) if final.exists() else ('', False)
        result['output_truncated'] = truncated
    else:
        captured = bounded_run(cmd, env=env, timeout=timeout)
        result.update(cli_pid=captured.pid, exit_code=captured.returncode,
                      timed_out=captured.timed_out, output_truncated=captured.truncated)
        text = captured.stdout + captured.stderr
    result['expected_response'] = expected in [line.strip() for line in text.splitlines()]
    result['seconds'] = round(time.monotonic()-started, 3)
    result['diagnostic_flags'] = {name: needle in text.lower() for name, needle in {
        'authentication_error': 'unauthorized', 'rate_limit': 'rate limit',
        'connection_error': 'connection error', 'model_error': 'model not found',
        'missing_dependency': 'modulenotfounderror', 'proxy_error': 'proxyerror'}.items()}
    if result['exit_code'] == 0 and result['expected_response']:
        hc('send', parent_id, expected)
        result['report_transport'] = 'hc send by deterministic wrapper of actual CLI response'
    if os.environ.get('NODUS_OFFLINE_DIAGNOSTIC'):
        result['offline_diagnostic'] = text[-16000:]
        result['offline_logs_truncated'] = {}
        result['offline_logs'] = offline_logs(PRIVATE/'hermes/logs', result['offline_logs_truncated'])
    publish_json(PRIVATE/'worker-result.json', result)


def main(mode):
    assert os.environ.get('NODUS_AGENT_SANDBOX') == '1' and os.geteuid() != 0
    file_limit = apply_file_limit()
    if mode in ('offline-hermes', 'offline-codex'):
        os.environ['NODUS_OFFLINE_DIAGNOSTIC'] = '1'
        mode = mode.removeprefix('offline-')
    os.nice(10)
    for part in ('run', 'tmp', 'state', 'config'):
        (PRIVATE/part).mkdir(mode=0o700)
    runtime = json.loads(Path('/work/runtime.json').read_text())
    host_home = Path(runtime['source']).parent.parent
    assert not (host_home/'.hermes/.env').exists()
    assert not (host_home/'.hermes/config.yaml').exists()
    assert not (host_home/'.codex/auth.json').exists()
    assert not Path('/var/run/docker.sock').exists()
    try:
        with socket.create_connection(('127.0.0.1', 8766), timeout=0.2):
            raise AssertionError('host Nodus API reachable')
    except OSError:
        pass
    from egress import bridge
    proxy = bridge()
    proxy_url = 'http://127.0.0.1:' + str(proxy.port)
    os.environ.update(HTTPS_PROXY=proxy_url, HTTP_PROXY=proxy_url,
                      https_proxy=proxy_url, http_proxy=proxy_url, NO_PROXY='')
    result = {'namespace_isolation': True, 'native_status_states': [], 'file_limit_bytes': file_limit,
              'credential_storage': 'memfd mounts; CLI state/output in private tmpfs'}
    try:
        if mode in ('preflight', 'hermes'):
            settings = {'base_url':'https://agentrouter.org/v1', 'key_env':'AGENTROUTER_API_KEY',
                        'transport':'codex_responses', 'discover_models':False}
            checked_stdout(hermes_command('config','set','providers.agentrouter',json.dumps(settings)), timeout=25)
            checked_stdout(hermes_command('config','set','model',
                json.dumps({'provider':'agentrouter', 'default':'gpt-6-astra'})), timeout=25)
        if mode == 'preflight':
            import urllib.request
            import urllib.error
            result['tls_preflight'] = {}
            for host in ('agentrouter.org', 'chatgpt.com'):
                try:
                    with urllib.request.urlopen(urllib.request.Request('https://'+host+'/', method='HEAD'), timeout=10) as response:
                        result['tls_preflight'][host] = response.status
                except urllib.error.HTTPError as error:
                    result['tls_preflight'][host] = error.code
                except Exception as error:
                    result['tls_preflight'][host] = type(error).__name__
            for name, cmd in [('codex', ['/codex', '--version']), ('hermes', hermes_command('--version'))]:
                p = bounded_run(cmd, timeout=25)
                result[name] = {'exit_code': p.returncode, 'output': (p.stdout+p.stderr)[-2000:],
                                'output_truncated': p.truncated, 'timed_out': p.timed_out}
            result['result'] = 'ready' if all(result[n]['exit_code'] == 0 and not result[n]['output_truncated']
                and not result[n]['timed_out'] for n in ('codex','hermes')) else 'not-ready'
        elif mode == 'codex-catalog':
            from run_agents import sanitize_result
            p = bounded_run(catalog_command(), timeout=25, limit=JSON_LIMIT)
            auth = json.loads((PRIVATE/'codex/auth.json').read_text())
            secrets = [v for v in auth.get('tokens', {}).values() if isinstance(v, str)]
            result.update(result='catalog-diagnostic', exit_code=p.returncode,
                          output_truncated=p.truncated, timed_out=p.timed_out,
                          diagnostic=sanitize_result(p.stderr, secrets)[-3000:])
            try:
                catalog = json.loads(p.stdout)
                result['catalog_json_received'] = True
                result['catalog_shape'] = type(catalog).__name__
            except ValueError:
                result['catalog_json_received'] = False
        else:
            hc('server', 'start')
            parent_info = hc('run','--bg','--name','receipt-parent','python3',__file__,'parent')
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            sock.settimeout(0.2)
            sock.connect(os.environ['HC_SOCKET'])
            sock.sendall(b'{"jsonrpc":"2.0","id":1,"method":"hello","params":{"generation":1,"framed":false}}\n')
            sock.sendall(b'{"jsonrpc":"2.0","id":2,"method":"events.subscribe","params":{"labels":{}}}\n')
            events, stop = [], threading.Event()
            def collect():
                buf = b''
                while not stop.is_set():
                    try:
                        data = sock.recv(8192)
                    except socket.timeout:
                        continue
                    except OSError:
                        break
                    if not data or len(buf)+len(data)>262144:
                        break
                    buf += data
                    while b'\n' in buf:
                        line, buf = buf.split(b'\n',1)
                        m = json.loads(line)
                        params = m.get('params', {})
                        if m.get('method') == 'event' and params.get('type') == 'status':
                            status = (params.get('data',{}).get('status') or {}).get('state')
                            if status in ('idle','working','blocked','error','done') and len(events)<64:
                                events.append((params.get('terminal'), status))
            thread = threading.Thread(target=collect, daemon=True)
            thread.start()
            started = time.monotonic()
            child = hc('run','--bg','--name','approved-'+mode,'--parent',parent_info['address'],
                       '--no-notify','python3',__file__,'worker',mode,parent_info['address'])
            while time.monotonic()-started < 58:
                if (PRIVATE/'worker-result.json').exists():
                    break
                time.sleep(0.2)
            if not (PRIVATE/'worker-result.json').exists():
                result['result'] = 'deadline'
            else:
                worker_text, truncated = read_bounded(PRIVATE/'worker-result.json', limit=JSON_LIMIT)
                if truncated:
                    raise RuntimeError('worker result exceeded byte limit')
                result.update(json.loads(worker_text))
                receipt = PRIVATE/'receipt.json'
                for _ in range(10):
                    if receipt.exists(): break
                    time.sleep(0.05)
                result['parent_received_actual_response'] = receipt.exists()
                result['native_status_states'] = [s for t,s in events if t == child['address']]
                result['child_parent_link'] = hc('get',child['address'])['parent'] == parent_info['address']
                result['result'] = 'passed' if result.get('expected_response') and result.get('exit_code') == 0 and receipt.exists() else 'failed'
                result['model'] = 'gpt-6-astra' if mode == 'hermes' else 'Codex CLI default; not overridden'
                if mode == 'codex' and result['result'] != 'passed':
                    auth = json.loads((PRIVATE/'codex/auth.json').read_text())
                    secret_values = [v for v in auth.get('tokens', {}).values() if isinstance(v, str)]
                    result['codex_diagnostic'] = codex_diagnostic(child['address'], secret_values)
            stop.set()
            sock.close()
            thread.join(timeout=1)
            hc('server','stop')
    finally:
        proxy.close()
    Path('/work/result.json').write_text(json.dumps(result))


if __name__ == '__main__':
    if sys.argv[1] == 'worker': worker(sys.argv[2], sys.argv[3])
    elif sys.argv[1] == 'parent': parent()
    else: main(sys.argv[1])
