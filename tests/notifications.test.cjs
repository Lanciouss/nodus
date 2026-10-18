const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const ts = require('typescript');
function load(environment = {}) {
  const exports = {};
  vm.runInNewContext(ts.transpileModule(fs.readFileSync('src/data/notifications.ts', 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText,
    { exports, require: () => ({ Platform: { OS: 'web' } }), Set, Date, ...environment });
  return exports;
}
test('notification polling never replays old events or repeats an acknowledged event', () => {
  const n = load(), seen = new Set(), since = Date.parse('2026-10-18T10:00:00Z');
  const old = { id: 'old', kind: 'command-accepted', device: 'Controller', at: '2026-10-18T09:00:00Z' };
  const next = { ...old, id: 'new', at: '2026-10-18T10:01:00Z' };
  assert.equal(n.freshNotices([old, next], seen, since).length, 1);
  assert.equal(n.freshNotices([old, next], seen, since).length, 0);
  assert.equal(n.freshNotices([{ ...next, id: 'unknown', kind: 'run-command' }], seen, since).length, 0);
});
test('notification titles distinguish accepted commands from completed device actions', () => {
  const n = load();
  assert.equal(n.presentNotice({ id: 'test', kind: 'command-accepted', device: 'Controller' }).title, 'Command accepted');
  assert.equal(n.presentNotice({ id: 'bad\nheader', kind: 'command-accepted', device: 'Controller' }), null);
  assert.match(n.presentNotice({ id: 'test', kind: 'command-unconfirmed', device: 'Controller' }).title, /unconfirmed/);
});
test('local alert delivery is optional when browser notifications are unavailable', async () => {
  const n = load(); assert.equal(await n.alertPermission(), 'unsupported');
  assert.equal(await n.deliverNormalAlert({ id: 'test', title: 'Test', body: 'No browser API needed.' }), 'unsupported');
  let calls = 0; const stop = n.subscribeNotices(() => calls++);
  n.announceNotice({ id: 'one' }); n.announceNotice({ id: 'one' }); assert.equal(calls, 1);
  stop(); n.announceNotice({ id: 'two' }); assert.equal(calls, 1);
});
test('native alerts report denial honestly and preserve bridge messages', async () => {
  const calls = [];
  let allowed = false;
  const n = load({ window: { webkit: { messageHandlers: { nodusAlerts: { postMessage: async message => { calls.push(message); return message.action === 'permission' ? 'granted' : allowed; } } } } } });
  const notice = { id: 'test-native', title: 'Test', body: 'Local alert' };
  assert.equal(n.nativeControllerPickerAvailable(), true);
  assert.equal(await n.alertPermission(true), 'granted');
  assert.equal(await n.deliverNormalAlert(notice), 'blocked');
  allowed = true;
  assert.equal(await n.deliverNormalAlert(notice), 'sent');
  assert.equal(calls[0].action, 'permission');
  assert.equal(calls.at(-1).action, 'show');
  assert.equal(calls.at(-1).id, notice.id);
});
test('unsupported browser constructors are never reported as a delivered alert', async () => {
  class BrowserNotification { static permission = 'granted'; constructor() { throw new TypeError('Use a service worker'); } }
  assert.equal(await load({ Notification: BrowserNotification }).deliverNormalAlert({ id: 'test', title: 'Test', body: 'Test' }), 'unsupported');
});
