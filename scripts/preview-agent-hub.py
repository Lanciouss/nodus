"""Loopback-only synthetic UI preview. No Herdr, power, SSH or external publisher."""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import time
from urllib.parse import parse_qs, urlsplit

p = argparse.ArgumentParser()
p.add_argument('webroot', type=Path)
p.add_argument('--port', type=int, default=8098)
a = p.parse_args()
repo = Path(__file__).resolve().parents[1]
cases = json.loads((repo / 'docs/api/agent-hub-v1.fixtures.json').read_text())['cases']
token, token_id = secrets.token_urlsafe(32), secrets.token_hex(8)
base = f'http://127.0.0.1:{a.port}'
def device(id, name, os, controller=False):
    return dict(id=id, revision=1, name=name, host='', remoteId=id, controllerId='fixture-hub', controller=dict(availability='always-on', wakeInstructions='', sendsWakePackets=True) if controller else None, wake={'method': 'none'}, timezone='Asia/Manila')
config = dict(schemaVersion=1, devices=[device('fixture-hub', 'Preview controller', 'debian', True), device('fixture-laptop', 'Preview laptop', 'arch'), device('fixture-offline', 'Unavailable device', 'windows')], connections=[dict(controllerId='fixture-hub', baseUrl=base)])
presentation = dict(themeName='graphite', contrast='high', reduceMotion=False, fluidBackground=True)
config['devices'][0]['remoteId'] = 'server'
session = dict(baseUrl=base, controllerId='fixture-api-identity', tokenId=token_id, token=token, username='preview', expiresAt=time.time()+86400)
scenario, mode, calls, paired_only = 'all-statuses', 'normal', {}, False
preview_cases = [*cases, 'auth-denied', 'module-unavailable', 'malformed']

class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args): pass
    def reply(self, data, status=200):
        body = json.dumps(data).encode()
        self.send_response(status); self.send_header('Content-Type', 'application/json'); self.send_header('Cache-Control', 'no-store'); self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)
    def page(self, html):
        body=html.encode(); self.send_response(200); self.send_header('Content-Type','text/html'); self.send_header('Cache-Control','no-store'); self.send_header('Content-Length',str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        global scenario, paired_only
        url = urlsplit(self.path); path = url.path
        if path == '/__preview__':
            paired_only=parse_qs(url.query).get('auth')==['paired']
            auth_script='localStorage.removeItem("nodus.owner-session.v1");localStorage.setItem("power-control.pairing.fixture-hub",'+json.dumps(json.dumps(session))+');' if paired_only else 'localStorage.setItem("nodus.owner-session.v1",'+json.dumps(json.dumps(session))+');'
            self.page('<html><body style="background:#101214;color:#eee;font:16px sans-serif;padding:40px"><h1>Isolated Nodus preview</h1><p>Synthetic devices and metadata only. No machine, account or provider changes.</p><button id="enter">Enter preview</button><p><a href="/__preview__?auth=paired">Use paired-only preview</a></p><p><a href="/__preview__">Use owner preview</a></p><h2>Scenarios</h2>'+''.join(f'<p><a style="color:#9de" href="/__scenario__?case={name}">{name}</a></p>' for name in preview_cases)+'<script>document.getElementById("enter").onclick=()=>{'+auth_script+'localStorage.setItem("power-control.devices.v1",'+json.dumps(json.dumps(config))+');localStorage.setItem("power-control.selected-profile.v1",JSON.stringify("fixture-hub"));location.href="/"}</script></body></html>'); return
        if path == '/__scenario__':
            selected = parse_qs(url.query).get('case', [''])[0]
            if selected in preview_cases: scenario=selected
            self.send_response(302); self.send_header('Location', '/'); self.end_headers(); return
        if path == '/__metrics__': self.reply(calls); return
        if path.startswith('/v1/'):
            calls[path] = calls.get(path, 0)+1
            if path == '/v1/account/status': self.reply({'configured': not paired_only}); return
            if self.headers.get('Authorization') != f'Bearer {token}': self.reply({'error': {'message': 'Preview sign-in required'}}, 401); return
            if path == '/v1/account': self.reply(dict(username='preview', workspace=dict(revision=1, configuration=config, presentation=presentation), sessions=[])); return
            if path == '/v1/devices': self.reply(dict(controllerId=session['controllerId'], devices=[dict(id=d['remoteId'], hostname=None, kind='controller' if d['controller'] else 'managed') for d in config['devices']])); return
            if path.startswith('/v1/devices/'):
                id=path.split('/')[-1]; reachable=id!='fixture-offline'
                self.reply(dict(id=id, observedAt=datetime.now(timezone.utc).isoformat(), reachability='reachable' if reachable else 'unavailable', hostname=None, os=dict(id='debian' if id=='server' else 'arch' if reachable else 'windows', idLike=[], name='Debian' if id=='server' else 'Arch Linux' if reachable else 'Windows'), capabilities={k:reachable for k in ['wakeNow','autoBoot','autoShutdown','shutdownNow','cancelShutdown','keepOnToday']}, pending=None, uptimeSeconds=14940 if reachable else None, rtcAlarm=None, schedules={'boot':None,'shutdown':None}, events=[])); return
            if path == '/v1/notifications': self.reply(dict(mode=mode, ntfyAvailable=True, ntfy=None, events=[], deliveryError=None)); return
            if path in ['/v1/agent-hub','/v1/agent-hub/events']:
                if scenario=='auth-denied': self.reply({'error':{'message':'Owner required'}},403); return
                if scenario=='module-unavailable': self.reply({'error':{'message':'Module unavailable'}},503); return
                if scenario=='malformed': self.reply({'schemaVersion':999}); return
                case=cases[scenario]; data=deepcopy(case['events' if path.endswith('/events') else 'overview'])
                # Rebase only synthetic clocks so live UI age labels remain useful.
                delta=time.time()-case['now']
                def clocks(value):
                    if isinstance(value,dict):
                        for k,v in value.items():
                            if k in ['publishedAt','observedAt'] and isinstance(v,(int,float)): value[k]=v+delta
                            else: clocks(v)
                    elif isinstance(value,list):
                        for v in value: clocks(v)
                clocks(data)
                if path.endswith('/events'):
                    q=parse_qs(url.query)
                    if q.get('generation') == [data['generation']] and q.get('cursor') == [str(data['cursor'])]: data.update(reset=False,events=[])
                self.reply(data); return
            self.reply({'error': {'message': 'Not available in synthetic preview'}},404); return
        candidate = a.webroot / path.lstrip('/')
        if not candidate.is_file() and not candidate.is_dir() and '.' not in Path(path).name: self.path='/index.html'
        super().do_GET()
    def do_POST(self):
        global mode
        if self.headers.get('Origin') != base or self.headers.get('Authorization') != f'Bearer {token}': self.reply({'error': {'message':'Forbidden'}},403); return
        length=int(self.headers.get('Content-Length','0'))
        if length>65536: self.reply({},413); return
        value=json.loads(self.rfile.read(length))
        if self.path == '/v1/notifications' and value.get('mode') in ['normal','ntfy','off']:
            mode=value['mode']; self.reply(dict(mode=mode, ntfyAvailable=True, ntfy=None, events=[], deliveryError=None)); return
        self.reply({'error': {'message': 'This isolated preview does not execute actions or publish alerts.'}},405)

print(f'Synthetic preview: {base}/__preview__', flush=True)
ThreadingHTTPServer(('127.0.0.1', a.port), partial(Handler, directory=str(a.webroot))).serve_forever()
