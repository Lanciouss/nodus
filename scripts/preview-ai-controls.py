"""Disposable loopback preview of real AI routes; synthetic devices/gateway only.

Never imports a machine adapter or uses installed state. No notifications,
provider inference, transcripts, power commands or SSH. All state is temporary.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import secrets
import sys
import tempfile
import time
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
import api
from ai_connection_service import ConnectionService, GatewayConnection
from owner_accounts import account_request

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('webroot', type=Path)
p.add_argument('--port', type=int, default=8105)
a = p.parse_args()
if not (a.webroot / 'index.html').is_file():
    p.error('Provide an existing exported web build.')
base = f'http://127.0.0.1:{a.port}'
api.WEB_ROOT = a.webroot.resolve()
scenario = 'normal'
probe_count = 0

def device(identifier, name, controller=False):
    return dict(id=identifier, revision=1, name=name, host='', remoteId='node1' if controller else identifier,
        controllerId='fixture-hub', controller=dict(availability='always-on', wakeInstructions='', sendsWakePackets=True) if controller else None,
        wake={'method': 'none'}, timezone='Asia/Manila')

config = dict(schemaVersion=1, devices=[device('fixture-hub', 'Preview controller', True), device('fixture-laptop', 'Preview laptop')],
    connections=[dict(controllerId='fixture-hub', baseUrl=base)])
presentation = dict(themeName='obsidian', contrast='high', reduceMotion=False, fluidBackground=True)

class Adapter:
    def list_devices(self):
        return [dict(id=d['remoteId'], hostname=None, kind='controller' if d['controller'] else 'managed') for d in config['devices']]
    def get_device(self, identifier):
        if identifier not in ('node1', 'fixture-laptop'):
            raise api.ApiError(404, 'not_found', 'Synthetic device not found.')
        return dict(id=identifier, observedAt=datetime.now(timezone.utc).isoformat(), reachability='reachable', hostname=None,
            os=dict(id='debian' if identifier == 'node1' else 'arch', idLike=[], name='Debian' if identifier == 'node1' else 'Arch Linux'),
            capabilities={k: False for k in ['wakeNow', 'autoBoot', 'autoShutdown', 'shutdownNow', 'cancelShutdown', 'keepOnToday']},
            pending=None, uptimeSeconds=3600, rtcAlarm=None, schedules=dict(boot=None, shutdown=None), events=[])
    def prepare(self, *_):
        raise api.ApiError(405, 'fixture_only', 'Power actions are unavailable in this preview.')
    execute = prepare

def probe(*_):
    global probe_count
    probe_count += 1
    return dict(connection='offline' if scenario == 'offline' else 'available',
        capabilities=dict(messages=scenario != 'offline', images=False, reply=False, approve=False))

class Handler(api.ApiHandler):
    def log_message(self, *_):
        pass
    def do_GET(self):
        global scenario
        path = urlsplit(self.path).path
        if path == '/__preview__':
            html = '<html><body style="background:#07090c;color:#f2f5f7;font:16px sans-serif;padding:32px"><h1>Isolated Nodus AI preview</h1><p>Temporary owner and devices. Actual AI HTTP routes with a synthetic gateway. No real chats or machine actions.</p><button id="enter">Enter AI preview</button><p>Fixture scenario: ' + scenario + '</p>'
            for name in ('normal', 'offline', 'unconfigured', 'denied', 'busy', 'save-failed', 'malformed'):
                html += f'<p><a style="color:#35d4e0" href="/__scenario__?case={name}">{name}</a></p>'
            html += '<script>document.getElementById("enter").onclick=()=>{localStorage.setItem("nodus.owner-session.v1",' + json.dumps(json.dumps({**owner, 'baseUrl': base})) + ');localStorage.setItem("power-control.devices.v1",' + json.dumps(json.dumps(config)) + ');localStorage.setItem("power-control.selected-profile.v1",JSON.stringify("fixture-hub"));location.href="/ai"}</script></body></html>'
            data = html.encode(); self.send_response(200); self.send_header('Content-Type', 'text/html'); self.send_header('Content-Length', str(len(data))); self.send_header('Cache-Control', 'no-store'); self.end_headers(); self.wfile.write(data)
            return
        if path == '/__scenario__':
            choice = parse_qs(urlsplit(self.path).query).get('case', [''])[0]
            if choice in ('normal', 'offline', 'unconfigured', 'denied', 'busy', 'save-failed', 'malformed'):
                scenario = choice
                self.server.ai_connections = None if choice == 'unconfigured' else registry
            self.send_response(302); self.send_header('Location', '/__preview__'); self.end_headers(); return
        if path == '/__metrics__':
            self.send_json(200, dict(synthetic=True, gatewayChecks=probe_count)); return
        super().do_GET()
    def handle_request(self, method):
        if self.path.startswith(('/v1/ai-connections', '/v1/ai-review-queue')):
            if scenario == 'denied': self.send_json(403, {'error': {'code': 'owner_required'}}); return
            if scenario == 'malformed': self.send_json(200, {'schemaVersion': 999}); return
            if scenario == 'save-failed' and method == 'POST': self.send_json(503, {'error': {'code': 'review_unavailable'}}); return
            if scenario == 'busy' and self.path.endswith('/check'): self.send_json(429, {'error': {'code': 'busy'}}); return
        super().handle_request(method)

with tempfile.TemporaryDirectory(prefix='nodus-ai-preview-') as temporary:
    state = api.ApiState(Path(temporary) / 'state.json')
    owner = account_request(state, '/v1/account/setup', 'POST', dict(username='preview', password=secrets.token_urlsafe(32),
        deviceName='Disposable preview', code=state.issue_pair_code(), configuration=config, presentation=presentation), '')
    bindings = [dict(id='hermes-hub', installationId='synthetic-hub-1', controllerId=state.value['controllerId'], deviceId='fixture-hub', deviceRevision=1, tool='hermes'),
        dict(id='hermes-laptop', installationId='synthetic-laptop-1', controllerId=state.value['controllerId'], deviceId='fixture-laptop', deviceRevision=1, tool='hermes')]
    registry = ConnectionService([GatewayConnection(binding, 'ws://127.0.0.1:1/api/ws', lambda: 'synthetic-only-not-a-ticket', 'synthetic', 'synthetic') for binding in bindings], probe=probe)
    server = api.ApiServer(('127.0.0.1', a.port), Adapter(), state, ai_connections=registry)
    server.RequestHandlerClass = Handler
    print(f'Disposable AI preview: {base}/__preview__', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
