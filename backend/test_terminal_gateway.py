import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from terminal_gateway import create_app, dimensions, load_config, ssh_command


class ValidationTests(unittest.TestCase):
    def test_dimensions_are_bounded_integers(self):
        self.assertEqual(dimensions({'cols': 80, 'rows': 24}), (80, 24))
        for value in ({'cols': True, 'rows': 20}, {'cols': 999, 'rows': 24}, {}, {'cols': 80, 'rows': 0}):
            with self.assertRaises(ValueError): dimensions(value)

    def test_config_rejects_shell_alias_injection_and_insecure_origin(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'config.json'
            for config in ({'origin': 'http://host', 'targets': {}}, {'origin': 'https://host', 'targets': {'server': {'alias': '-oProxyCommand=bad', 'label': 'account'}}}):
                path.write_text(json.dumps(config))
                with self.assertRaises(ValueError): load_config(path)
            path.write_text(json.dumps({'origin': 'https://host:8444', 'targets': {}}))
            self.assertEqual(load_config(path)['targets'], {})

    def test_ssh_security_options(self):
        command = ssh_command('target')
        for option in ('StrictHostKeyChecking=yes', 'BatchMode=yes', 'ForwardAgent=no', 'ClearAllForwardings=yes', 'EscapeChar=none'):
            self.assertIn(option, command)
        self.assertEqual(command[-1], 'target')


class GatewayTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.allowed = True
        async def devices(request):
            if not self.allowed or request.headers.get('Authorization') != 'Bearer test-only':
                raise web.HTTPUnauthorized()
            return web.json_response({'devices': [{'id': 'server'}]})
        upstream = web.Application()
        upstream.router.add_get('/v1/devices', devices)
        upstream.router.add_get('/v1/health', lambda r: web.json_response({'apiVersion': 1}))
        self.upstream = TestServer(upstream)
        await self.upstream.start_server()
        self.client = TestClient(TestServer(create_app({'origin': 'https://private.test', 'targets': {
            'server': {'alias': 'test', 'label': 'test@host'},
            'unknown': {'alias': 'test', 'label': 'test@host'},
        }}, str(self.upstream.make_url('')).rstrip('/'))))
        await self.client.start_server()

    async def asyncTearDown(self):
        await self.client.close()
        await self.upstream.close()

    async def test_proxy_and_auth(self):
        response = await self.client.get('/v1/health')
        self.assertEqual(await response.json(), {'apiVersion': 1})
        self.assertEqual((await self.client.get('/terminal/server/info')).status, 401)
        response = await self.client.get('/terminal/server/info', headers={'Authorization': 'Bearer test-only'})
        self.assertEqual((await response.json())['destination'], 'test@host')
        self.assertEqual((await self.client.get('/terminal/unknown/info', headers={'Authorization': 'Bearer test-only'})).status, 403)
        self.assertEqual((await self.client.get('/terminal/missing/info', headers={'Authorization': 'Bearer test-only'})).status, 404)

    async def test_wrong_origin_rejected(self):
        response = await self.client.get('/terminal/server/socket', headers={'Origin': 'https://evil.test'})
        self.assertEqual(response.status, 403)

    async def test_invalid_pairing_never_starts_ssh(self):
        with patch('terminal_gateway.asyncio.create_subprocess_exec') as spawn:
            ws = await self.client.ws_connect('/terminal/server/socket', origin='https://private.test')
            await ws.send_json({'token': 'invalid', 'cols': 80, 'rows': 24})
            self.assertEqual((await ws.receive_json())['type'], 'error')
            await ws.close()
            spawn.assert_not_called()

    async def test_pty_input_resize_and_disconnect_cleanup(self):
        # Exercise the PTY bridge with a local echo process, never a real device.
        with patch('terminal_gateway.ssh_command', return_value=['/bin/cat']):
            ws = await self.client.ws_connect('/terminal/server/socket', origin='https://private.test')
            await ws.send_json({'token': 'test-only', 'cols': 80, 'rows': 24})
            self.assertEqual((await ws.receive_json())['type'], 'started')
            await ws.send_json({'type': 'resize', 'cols': 100, 'rows': 30})
            await ws.send_json({'type': 'input', 'data': 'hello\n'})
            output = await asyncio.wait_for(ws.receive(), 2)
            self.assertIn(b'hello', output.data)
            await ws.close()
        await asyncio.sleep(.05)
        self.assertEqual(len(self.client.server.app['sessions']), 0)

    async def test_revoking_pairing_closes_open_shell(self):
        with patch('terminal_gateway.ssh_command', return_value=['/bin/cat']), patch('terminal_gateway.AUTH_CHECK_SECONDS', .01):
            ws = await self.client.ws_connect('/terminal/server/socket', origin='https://private.test')
            await ws.send_json({'token': 'test-only', 'cols': 80, 'rows': 24})
            self.assertEqual((await ws.receive_json())['type'], 'started')
            self.allowed = False
            result = await asyncio.wait_for(ws.receive_json(), 2)
            self.assertEqual(result['type'], 'error')
            await ws.receive()
            await ws.close()
        await asyncio.sleep(.05)
        self.assertEqual(len(self.client.server.app['sessions']), 0)

    async def test_incomplete_proxy_bodies_expire_before_upstream(self):
        for framing in (b'Content-Length: 80\r\n\r\n{', b'Transfer-Encoding: chunked\r\n\r\n1\r\n{\r\n'):
            with self.subTest(framing=framing), patch('terminal_gateway.PROXY_BODY_TIMEOUT', .05):
                reader, writer = await asyncio.open_connection(self.client.server.host, self.client.server.port)
                try:
                    writer.write(b'POST /v1/unpair HTTP/1.1\r\nHost: private.test\r\nContent-Type: application/json\r\n' + framing)
                    await writer.drain()
                    response = await asyncio.wait_for(reader.read(4096), 2)
                    self.assertTrue(response.startswith(b'HTTP/1.1 408'))
                    self.assertIn(b'Connection: close', response)
                finally:
                    writer.close()
                    await writer.wait_closed()

    async def test_complete_proxy_body_remains_usable(self):
        response = await self.client.get('/v1/health')
        self.assertEqual(response.status, 200)
        self.assertEqual(await response.json(), {'apiVersion': 1})
