"""Capability-only wire tests against disposable random-port loopback fixtures.

No Hermes process, credential file, live session or model provider is used.
"""
import asyncio
import importlib
import secrets
import unittest

from unittest.mock import patch

from aiohttp import WSMsgType, web
from aiohttp.test_utils import TestServer


class GatewayProbeTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.ticket = secrets.token_urlsafe(32)
        self.instance = 'fixture-instance'
        self.profile = 'fixture-profile'
        self.requests = []
        self.handshakes = []
        self.response = {
            'jsonrpc': '2.0', 'id': 'nodus-describe',
            'result': {'instance_id': self.instance, 'profile_id': self.profile,
                       'capabilities': ['session-transcript-v1', 'unknown-future-v1'],
                       'authority_epoch': 1,
                       'session_create': {'sources': ['cli'], 'parameters': []}},
        }
        self.protocols = ['hermes-gateway-v1']
        self.mode = 'normal'
        self.redirected = []
        app = web.Application()
        app.router.add_get('/api/ws', self.handle)
        app.router.add_get('/unexpected', self.unexpected)
        self.server = TestServer(app, host='127.0.0.1', port=0)
        await self.server.start_server()
        self.addAsyncCleanup(self.server.close)
        self.endpoint = f'ws://127.0.0.1:{self.server.port}/api/ws'

    async def unexpected(self, request):
        self.redirected.append(True)
        return web.Response(status=400)

    async def handle(self, request):
        self.handshakes.append(dict(request.headers))
        if self.mode == 'redirect':
            raise web.HTTPFound('/unexpected')
        ws = web.WebSocketResponse(protocols=self.protocols, autoping=False)
        await ws.prepare(request)
        async for message in ws:
            if message.type == WSMsgType.TEXT:
                self.requests.append(message.json())
                if len(self.requests) == 1:
                    if self.mode == 'stall':
                        await asyncio.sleep(0.3)
                    elif self.mode == 'oversize':
                        await ws.send_str('x' * 65537)
                        continue
                    elif self.mode == 'binary':
                        await ws.send_bytes(b'private-content')
                        continue
                    elif self.mode == 'malformed':
                        await ws.send_str('{')
                        continue
                    elif self.mode == 'ready':
                        await ws.send_json({'jsonrpc': '2.0', 'method': 'event', 'params': {'type': 'gateway.ready', 'payload': {'session_authority': True}}})
                    elif self.mode == 'close':
                        await ws.close()
                        continue
                    if not ws.closed and request.transport and not request.transport.is_closing():
                        await ws.send_json(self.response)
        return ws

    async def probe(self, **changes):
        try:
            module = importlib.import_module('hermes_gateway_probe')
        except ModuleNotFoundError:
            self.fail('Capability-only probe is not implemented.')
        args = {'endpoint': self.endpoint, 'ticket': self.ticket,
                'expected_instance': self.instance, 'expected_profile': self.profile}
        args.update(changes)
        return await asyncio.to_thread(module.probe_gateway, **args)

    def expected(self, connection, messages=False):
        return {'connection': connection,
                'capabilities': {'messages': messages, 'images': False,
                                 'reply': False, 'approve': False}}

    async def test_invalid_config_is_rejected_before_creating_any_network_client(self):
        invalid = {
            'endpoint': [None, 12, True, [], '',
                         'ws://localhost:12345/api/ws', 'wss://127.0.0.1:12345/api/ws',
                         'http://127.0.0.1:12345/api/ws', 'ws://127.0.0.2:12345/api/ws',
                         'ws://2130706433:12345/api/ws', 'ws://127.1:12345/api/ws',
                         'ws://[::ffff:127.0.0.1]:12345/api/ws',
                         'ws://[0:0:0:0:0:0:0:1]:12345/api/ws',
                         'ws://[::1%25lo]:12345/api/ws',
                         'ws://user:private-value@127.0.0.1:12345/api/ws',
                         'ws://127.0.0.1/api/ws', 'ws://127.0.0.1:0/api/ws',
                         'ws://127.0.0.1:65536/api/ws', 'ws://127.0.0.1:0123/api/ws',
                         self.endpoint + '?', self.endpoint + '#',
                         self.endpoint + '?ticket=private-value', self.endpoint + '#private-value',
                         self.endpoint + '/', self.endpoint + '\n', '\t' + self.endpoint,
                         ' ' + self.endpoint, self.endpoint.replace('/api/', '/./api/'),
                         self.endpoint.replace('/ws', '/%77s'),
                         self.endpoint.replace('/api/', '/private-value\\api/'),
                         self.endpoint.replace('/api/', '/a\x00pi/')],
            'ticket': [None, 1, True, [], '', 'x' * 257, 'dummy secret',
                       'dummy\nsecret', 'dummy\rsecret', 'dummy,secret', 'dummy.secret',
                       'dummy/secret', 'dummy=secret', 'é'],
            'expected_instance': [None, 1, True, [], '', 'x' * 129, '\nprivate-value',
                                  'private\x7fvalue', 'private\x00value', '\ud800'],
            'expected_profile': [None, 1, True, {}, '', 'x' * 129, '\tprivate-value',
                                 'private\x85value', '\udfff'],
        }
        with patch('aiohttp.ClientSession', side_effect=AssertionError('Network client created')) as client:
            for field, values in invalid.items():
                for value in values:
                    with self.subTest(field=field, value=value):
                        with self.assertRaises(ValueError) as error:
                            await self.probe(**{field: value})
                        self.assertEqual(str(error.exception), 'Invalid gateway probe configuration.')
            client.assert_not_called()
        self.assertEqual(self.handshakes, [])

    async def test_unsupported_identity_mismatch_and_malformed_replies_fail_closed(self):
        import copy
        original = copy.deepcopy(self.response)
        self.response['result']['capabilities'] = ['event-replay-v1']
        self.assertEqual(await self.probe(), self.expected('unsupported'))
        for field, value in [('instance_id', 'other'), ('profile_id', 'other'),
                             ('capabilities', 'session-transcript-v1'),
                             ('capabilities', [True]), ('capabilities', ['x'] * 65)]:
            with self.subTest(field=field):
                self.requests.clear()
                self.response = copy.deepcopy(original)
                self.response['result'][field] = value
                self.assertEqual(await self.probe(), self.expected('incompatible'))
        for response in [None, [], {'error': {'message': 'PRIVATE-ERROR'}},
                         {**original, 'id': 'other'}, {**original, 'jsonrpc': '1.0'},
                         {**original, 'method': 'approval.respond'}]:
            self.requests.clear()
            self.response = response
            self.assertEqual(await self.probe(), self.expected('incompatible'))

    async def test_redirect_never_reaches_target(self):
        self.mode = 'redirect'
        self.assertEqual(await self.probe(), self.expected('incompatible'))
        self.assertEqual(self.redirected, [])

    async def test_frame_bounds_and_disconnect(self):
        for mode, expected in [('oversize', 'incompatible'), ('malformed', 'incompatible'),
                               ('binary', 'incompatible'), ('close', 'offline'), ('ready', 'available')]:
            with self.subTest(mode=mode):
                self.requests.clear()
                self.mode = mode
                self.assertEqual(await self.probe(), self.expected(expected, expected == 'available'))

    async def test_deadline_bounds_a_stalled_reply(self):
        import time
        self.mode = 'stall'
        with patch('hermes_gateway_probe.DEADLINE', 0.05, create=True):
            start = time.monotonic()
            self.assertEqual(await self.probe(), self.expected('offline'))
            self.assertLess(time.monotonic() - start, 0.2)

    async def test_wrong_subprotocol_sends_no_rpc(self):
        self.protocols = []
        with patch('aiohttp.web_ws.ws_logger.warning'):
            self.assertEqual(await self.probe(), self.expected('incompatible'))
        self.assertEqual(self.requests, [])

    async def test_only_describe_is_sent_and_only_message_capability_is_projected(self):
        self.assertEqual(await self.probe(), self.expected('available', True))
        self.assertEqual(self.requests, [
            {'jsonrpc': '2.0', 'id': 'nodus-describe',
             'method': 'runtime.describe', 'params': {}},
        ])
        self.assertEqual(len(self.handshakes), 1)
        self.assertEqual(self.handshakes[0]['Sec-WebSocket-Protocol'].split(','),
                         ['hermes-gateway-v1', 'hermes-gateway-ticket.' + self.ticket])
        self.assertNotIn('Authorization', self.handshakes[0])
        self.assertNotIn('Cookie', self.handshakes[0])


if __name__ == '__main__':
    unittest.main()
