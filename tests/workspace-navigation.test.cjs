const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const vm = require('node:vm');
const ts = require('typescript');

function harness({ reduced = false, supported = true, pathname = '/' } = {}) {
  const callbacks = [], calls = [];
  const router = { push: (...args) => calls.push(['push', ...args]), replace: (...args) => calls.push(['replace', ...args]), back: () => calls.push(['back']) };
  const document = { documentElement: { dataset: {} } };
  if (supported) document.startViewTransition = callback => {
    callbacks.push(callback);
    return { skipTransition() {}, finished: Promise.resolve() };
  };
  const context = { exports: {}, document, window: { location: { pathname }, matchMedia: () => ({ matches: reduced }) }, require: name => {
    if (name === 'expo-router') return { useRouter: () => router };
    if (name === 'react') return { useMemo: fn => fn() };
    if (name === 'react-dom') return { flushSync: fn => fn() };
    if (name === './navigation-guard') return { requestNavigation: fn => fn() };
    if (name === './morphing-page-transition') return { runMorphNavigation: fn => fn() };
    return {};
  } };
  vm.runInNewContext(ts.transpileModule(fs.readFileSync('src/components/power/use-motion-router.web.ts', 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText, context);
  return { api: context.exports, callbacks, calls, document };
}

test('page navigation is immediate and cancels an older pending visual callback', () => {
  const h = harness(); const router = h.api.useRouter();
  h.api.transitionScene(() => router.push('/terminal'));
  router.push('/schedules');
  assert.deepEqual(h.calls, [['push', '/schedules']]);
  h.callbacks[0]();
  assert.deepEqual(h.calls, [['push', '/schedules']]);
});

test('tab transitions follow dock order and device details move forward', () => {
  for (const [pathname, target, direction] of [
    ['/settings', '/', 'back'], ['/terminal', '/schedules', 'forward'],
    ['/settings', { pathname: '/devices/detail', params: { id: 'device' } }, 'forward'],
  ]) {
    const h = harness({ pathname });
    h.api.useRouter().push(target);
    assert.equal(h.document.documentElement.dataset.navDirection, direction);
    assert.equal(h.callbacks.length, 0);
    assert.deepEqual(h.calls, [['push', target]]);
  }
});

test('reduced motion and unsupported browsers navigate immediately', () => {
  for (const options of [{ reduced: true }, { supported: false }]) {
    const h = harness(options);
    h.api.useRouter().replace('/');
    assert.deepEqual(h.calls, [['replace', '/']]);
    assert.equal(h.callbacks.length, 0);
    assert.equal(h.document.documentElement.dataset.navDirection, 'back');
  }
});

test('terminal close state does not wait for the visual exit to finish', () => {
  const h = harness(); let connected = true;
  h.api.transitionScene(() => { connected = false; }, true);
  h.callbacks[0]();
  assert.equal(connected, false);
});

test('the app Reduce Motion preference also bypasses browser scene transitions', () => {
  const h = harness(); h.document.documentElement.dataset.reduceMotion = 'true';
  h.api.useRouter().push('/settings');
  assert.deepEqual(h.calls, [['push', '/settings']]);
  assert.equal(h.callbacks.length, 0);
});
