"""Regression verification of the existing gateway, not a new stream transport."""
import asyncio
import json
import os
from pathlib import Path
import secrets
import tempfile
import threading
import unittest
from aiohttp.test_utils import TestClient, TestServer
from agent_hub import SnapshotReader
from api import ApiServer, ApiState
from owner_accounts import account_request
from terminal_gateway import create_app
from test_api import FakeAdapter
from test_agent_hub import sample
from test_owner_accounts import CONFIG, PRESENTATION


class HubGatewayTests(unittest.IsolatedAsyncioTestCase):
    async def test_gateway_forwards_bounded_owner_polls_and_revocation(self):
        with tempfile.TemporaryDirectory() as directory:
            state = ApiState(Path(directory) / 'state.json')
            owner = await asyncio.to_thread(account_request, state, '/v1/account/setup', 'POST', {
                'username': 'FixtureOwner', 'password': secrets.token_urlsafe(24),
                'deviceName': 'Fixture', 'code': state.issue_pair_code(),
                'configuration': CONFIG, 'presentation': PRESENTATION}, '')
            legacy = state.pair(state.issue_pair_code())
            path = Path(directory) / 'snapshot.json'
            path.write_text(json.dumps(sample())); path.chmod(0o600)
            api = ApiServer(('127.0.0.1', 0), FakeAdapter(), state)
            api.agent_hub = SnapshotReader(str(path), os.getuid())
            thread = threading.Thread(target=api.serve_forever)
            thread.start()
            client = TestClient(TestServer(create_app({}, upstream=f'http://127.0.0.1:{api.server_port}')))
            try:
                await client.start_server()
                headers = {'Authorization': 'Bearer ' + owner['token']}
                reply = await client.get('/v1/agent-hub/events', headers=headers)
                self.assertEqual(reply.status, 200)
                self.assertEqual(reply.headers['Cache-Control'], 'no-store')
                feed = await reply.json()
                self.assertEqual(len(feed['events']), 1)
                suffix = '?generation=' + feed['generation'] + '&cursor=' + str(feed['cursor'])
                reply = await client.get('/v1/agent-hub/events' + suffix, headers=headers)
                self.assertEqual((await reply.json())['events'], [])
                reply = await client.get('/v1/agent-hub/events', headers={'Authorization': 'Bearer ' + legacy['token']})
                self.assertEqual(reply.status, 403); await reply.read()
                account_request(state, '/v1/account/revoke', 'POST', {'sessionId': owner['tokenId']}, headers['Authorization'])
                reply = await client.get('/v1/agent-hub/events', headers=headers)
                self.assertEqual(reply.status, 401); await reply.read()
                reply = await client.get('/v1/devices', headers={'Authorization': 'Bearer ' + legacy['token']})
                self.assertEqual(reply.status, 200); await reply.read()
            finally:
                await client.close()
                await asyncio.to_thread(api.shutdown)
                api.server_close(); thread.join()


if __name__ == '__main__':
    unittest.main()
