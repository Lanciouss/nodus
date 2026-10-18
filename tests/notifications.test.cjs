const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const ts = require('typescript');
function load() {
  const exports = {};
  vm.runInNewContext(ts.transpileModule(fs.readFileSync('src/data/notifications.ts', 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText,
    { exports, require: () => ({ Platform: { OS: 'web' } }), Set, Date });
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
  await n.deliverNormalAlert({ id: 'test', title: 'Test', body: 'No browser API needed.' });
  let calls = 0; const stop = n.subscribeNotices(() => calls++);
  n.announceNotice({ id: 'one' }); n.announceNotice({ id: 'one' }); assert.equal(calls, 1);
  stop(); n.announceNotice({ id: 'two' }); assert.equal(calls, 1);
});
