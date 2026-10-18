#!/usr/bin/env python3
"""Private web gateway with opt-in SSH terminals; run as an unprivileged user."""
import asyncio
import contextlib
import fcntl
import json
import os
from pathlib import Path
import pty
import re
import signal
import struct
import termios
import time

from aiohttp import ClientError, ClientSession, ClientTimeout, WSMsgType, web

CONFIG = Path(os.environ.get('POWER_TERMINAL_CONFIG', '/etc/power-control-terminal.json'))
AUTH_CHECK_SECONDS = 15
PROXY_BODY_TIMEOUT = 10
ID = re.compile(r'^[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}$')


def load_config(path):
    config = json.loads(path.read_text())
    origin = config.get('origin', '')
    from urllib.parse import urlsplit
    url = urlsplit(origin)
    if url.scheme != 'https' or not url.hostname or url.path or url.query or url.fragment or url.username or url.password:
        raise ValueError('Set origin to the private HTTPS app origin, with no trailing slash.')
    for device, target in config.get('targets', {}).items():
        if not ID.fullmatch(device) or not ID.fullmatch(target.get('alias', '')):
            raise ValueError('Target IDs and SSH aliases must be simple identifiers.')
        if not isinstance(target.get('label'), str) or not target['label'].strip() or len(target['label']) > 120:
            raise ValueError('Every target needs an account@host label.')
    return config


def dimensions(value):
    cols, rows = value.get('cols'), value.get('rows')
    if type(cols) is not int or type(rows) is not int or not 2 <= cols <= 400 or not 2 <= rows <= 200:
        raise ValueError('Invalid terminal dimensions.')
    return cols, rows


async def authorized(app, token, device):
    if not isinstance(token, str) or not 1 <= len(token) <= 256:
        raise web.HTTPUnauthorized(text='Pair the controller first.')
    async with app['client'].get(app['upstream'] + '/v1/devices', headers={'Authorization': 'Bearer ' + token}) as response:
        if response.status != 200:
            raise web.HTTPUnauthorized(text='Pairing expired or was revoked. Pair the controller again.')
        data = await response.json()
    if device not in {item['id'] for item in data['devices']}:
        raise web.HTTPForbidden(text='This controller does not manage the selected device.')


def target_for(app, device):
    target = app['config'].get('targets', {}).get(device)
    if not target:
        raise web.HTTPNotFound(text='Terminal access is not enabled for this device. Configure its SSH target on the controller.')
    return target


async def info(request):
    target = target_for(request.app, request.match_info['device'])
    header = request.headers.get('Authorization', '')
    await authorized(request.app, header[7:] if header.startswith('Bearer ') else '', request.match_info['device'])
    return web.json_response({'destination': target['label'], 'sessionMinutes': 30, 'idleMinutes': 5}, headers={'Cache-Control': 'no-store'})


def ssh_command(alias):
    return ['/usr/bin/ssh', '-F', '/etc/power-control-terminal/ssh_config', '-tt',
            '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes', '-o', 'ConnectTimeout=10',
            '-o', 'ServerAliveInterval=15', '-o', 'ServerAliveCountMax=2',
            '-o', 'ForwardAgent=no', '-o', 'ClearAllForwardings=yes',
            '-o', 'PermitLocalCommand=no', '-o', 'EscapeChar=none', alias]


async def terminal(request):
    app = request.app
    if request.headers.get('Origin') != app['config']['origin']:
        raise web.HTTPForbidden(text='Open the terminal from the private app address.')
    device = request.match_info['device']
    target = target_for(app, device)
    if len(app['sessions']) >= 4:
        raise web.HTTPServiceUnavailable(text='All terminal sessions are in use. Close another session first.')
    ws = web.WebSocketResponse(max_msg_size=16384, heartbeat=15)
    app['sessions'].add(ws)
    proc = None
    master = None
    tasks = []
    try:
        await ws.prepare(request)
        hello = await asyncio.wait_for(ws.receive_json(), 10)
        if not isinstance(hello, dict):
            raise ValueError('Invalid connection request.')
        token = hello.get('token')
        await authorized(app, token, device)
        cols, rows = dimensions(hello)
        master, slave = pty.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', rows, cols, 0, 0))
        try:
            proc = await asyncio.create_subprocess_exec(*ssh_command(target['alias']), stdin=slave, stdout=slave, stderr=slave,
                start_new_session=True, env={**os.environ, 'TERM': 'xterm-256color'})
        finally:
            os.close(slave)
        os.set_blocking(master, False)
        await ws.send_json({'type': 'started'})
        loop = asyncio.get_running_loop()
        started = last_input = time.monotonic()

        async def output():
            while True:
                ready = loop.create_future()
                def readable():
                    if not ready.done():
                        ready.set_result(None)
                loop.add_reader(master, readable)
                try:
                    await ready
                finally:
                    loop.remove_reader(master)
                try:
                    data = os.read(master, 8192)
                except OSError:
                    break
                if not data:
                    break
                await ws.send_bytes(data)

        async def input_():
            nonlocal last_input
            async for message in ws:
                if message.type != WSMsgType.TEXT:
                    break
                value = json.loads(message.data)
                if not isinstance(value, dict):
                    raise ValueError('Invalid terminal message.')
                if value.get('type') == 'input' and isinstance(value.get('data'), str):
                    last_input = time.monotonic()
                    pending = value['data'].encode()
                    while pending:
                        try:
                            count = os.write(master, pending)
                            pending = pending[count:]
                        except BlockingIOError:
                            await asyncio.sleep(0.01)
                elif value.get('type') == 'resize':
                    c, r = dimensions(value)
                    fcntl.ioctl(master, termios.TIOCSWINSZ, struct.pack('HHHH', r, c, 0, 0))
                    with contextlib.suppress(ProcessLookupError):
                        os.kill(proc.pid, signal.SIGWINCH)
                else:
                    raise ValueError('Unknown terminal message.')

        async def expiry():
            while True:
                await asyncio.sleep(AUTH_CHECK_SECONDS)
                await authorized(app, token, device)
                if time.monotonic() - started >= 1800 or time.monotonic() - last_input >= 300:
                    await ws.send_json({'type': 'error', 'message': 'Session expired. Reconnect to start a new shell.'})
                    return

        tasks = [asyncio.create_task(fn()) for fn in (input_, output, expiry)]
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    except (ValueError, asyncio.TimeoutError, web.HTTPException):
        if ws.prepared and not ws.closed:
            await ws.send_json({'type': 'error', 'message': 'Session could not continue. Check pairing and terminal settings, then reconnect.'})
    except (OSError, ConnectionError, ClientError):
        if ws.prepared and not ws.closed:
            await ws.send_json({'type': 'error', 'message': 'SSH connection failed. Check the device and its server-side SSH configuration.'})
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        if master is not None:
            os.close(master)
        if proc is not None:
            if proc.returncode is None:
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(proc.pid, signal.SIGTERM)
                try:
                    await asyncio.wait_for(proc.wait(), 2)
                except asyncio.TimeoutError:
                    with contextlib.suppress(ProcessLookupError):
                        os.killpg(proc.pid, signal.SIGKILL)
                    await proc.wait()
        app['sessions'].discard(ws)
        await ws.close()
    return ws


async def proxy(request):
    # The upstream is fixed loopback, never a browser-supplied destination.
    headers = {k: v for k, v in request.headers.items() if k.lower() in {'authorization', 'content-type', 'accept'}}
    try:
        body = await asyncio.wait_for(request.read(), PROXY_BODY_TIMEOUT)
    except asyncio.TimeoutError:
        error = web.HTTPRequestTimeout(text='Request body timed out. Send the complete request again.')
        error.force_close()
        raise error from None
    async with request.app['client'].request(request.method, request.app['upstream'] + request.rel_url.raw_path_qs,
            headers=headers, data=body, allow_redirects=False) as upstream:
        response = web.StreamResponse(status=upstream.status, headers={k: v for k, v in upstream.headers.items()
            if k.lower() not in {'connection', 'transfer-encoding', 'content-length', 'content-encoding'}})
        await response.prepare(request)
        async for chunk in upstream.content.iter_chunked(65536):
            await response.write(chunk)
        await response.write_eof()
        return response


async def lifecycle(app):
    async with ClientSession(timeout=ClientTimeout(total=30)) as client:
        app['client'] = client
        yield
        await asyncio.gather(*(ws.close(code=1001, message=b'Service restarting') for ws in list(app['sessions'])))


def create_app(config, upstream='http://127.0.0.1:8766'):
    app = web.Application(client_max_size=65536)
    app['config'], app['upstream'], app['sessions'] = config, upstream, set()
    app.cleanup_ctx.append(lifecycle)
    app.router.add_get('/terminal/{device}/info', info)
    app.router.add_get('/terminal/{device}/socket', terminal)
    app.router.add_route('*', '/{path:.*}', proxy)
    return app


if __name__ == '__main__':
    if os.geteuid() == 0:
        raise SystemExit('Run the terminal gateway as an unprivileged service account.')
    web.run_app(create_app(load_config(CONFIG)), host='127.0.0.1', port=8767, access_log=None)
