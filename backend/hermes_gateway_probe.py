"""One-shot canonical Hermes capability projection; never a session client."""
import asyncio
import re


def _validate_config(endpoint, ticket, expected_instance, expected_profile):
    target = re.fullmatch(r'ws://(?:127\.0\.0\.1|\[::1\]):([1-9][0-9]{0,4})/api/ws', endpoint) if isinstance(endpoint, str) else None
    if (not target or int(target[1]) > 65535
            or not isinstance(ticket, str) or not re.fullmatch(r'[A-Za-z0-9_-]{16,256}', ticket)
            or any(not isinstance(value, str) or not re.fullmatch(r'[\x20-\x7e]{1,128}', value)
                   for value in (expected_instance, expected_profile))):
        raise ValueError('Invalid gateway probe configuration.')

import json
import aiohttp

DEADLINE = 2.0


class _ProtocolError(Exception):
    pass


async def _reject_redirect(*_args):
    raise _ProtocolError()


def _result(connection, messages=False):
    return {'connection': connection,
            'capabilities': {'messages': messages, 'images': False,
                             'reply': False, 'approve': False}}


async def _probe(endpoint, ticket, expected_instance, expected_profile):
    trace = aiohttp.TraceConfig()
    trace.on_request_redirect.append(_reject_redirect)
    try:
        async with asyncio.timeout(DEADLINE):
            async with aiohttp.ClientSession(trust_env=False, cookie_jar=aiohttp.DummyCookieJar(),
                    timeout=aiohttp.ClientTimeout(total=DEADLINE), trace_configs=[trace]) as session:
                async with session.ws_connect(endpoint,
                        protocols=['hermes-gateway-v1', 'hermes-gateway-ticket.' + ticket],
                        max_msg_size=65536, autoping=False, compress=0,
                        timeout=aiohttp.ClientWSTimeout(ws_receive=DEADLINE, ws_close=0.05)) as ws:
                    if ws.protocol != 'hermes-gateway-v1':
                        return _result('incompatible')
                    await ws.send_json({'jsonrpc': '2.0', 'id': 'nodus-describe',
                                        'method': 'runtime.describe', 'params': {}})
                    for _ in range(16):
                        message = await ws.receive()
                        if message.type in (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.CLOSED):
                            return _result('offline')
                        if message.type != aiohttp.WSMsgType.TEXT:
                            return _result('incompatible')
                        frame = json.loads(message.data)
                        if not isinstance(frame, dict) or frame.get('jsonrpc') != '2.0':
                            return _result('incompatible')
                        # Only the canonical, content-free readiness notification is tolerated.
                        if frame.get('method') == 'event' and 'id' not in frame:
                            params = frame.get('params')
                            if (isinstance(params, dict) and params.get('type') == 'gateway.ready'
                                    and isinstance(params.get('payload'), dict)
                                    and params['payload'].get('session_authority') is True):
                                continue
                        if frame.get('id') != 'nodus-describe' or 'method' in frame or 'error' in frame:
                            return _result('incompatible')
                        result = frame.get('result')
                        if (not isinstance(result, dict) or result.get('instance_id') != expected_instance
                                or result.get('profile_id') != expected_profile):
                            return _result('incompatible')
                        capabilities = result.get('capabilities')
                        if (not isinstance(capabilities, list) or len(capabilities) > 64
                                or any(not isinstance(item, str) or not re.fullmatch(r'[a-z0-9-]{1,64}', item)
                                       for item in capabilities)):
                            return _result('incompatible')
                        messages = 'session-transcript-v1' in capabilities
                        return _result('available' if messages else 'unsupported', messages)
                    return _result('incompatible')
    except (_ProtocolError, ValueError, RecursionError, aiohttp.WSServerHandshakeError):
        return _result('incompatible')
    except (TimeoutError, OSError, aiohttp.ClientError):
        return _result('offline')


def probe_gateway(endpoint, ticket, expected_instance, expected_profile):
    """Synchronous probe for use by the server's request worker."""
    _validate_config(endpoint, ticket, expected_instance, expected_profile)
    return asyncio.run(_probe(endpoint, ticket, expected_instance, expected_profile))
