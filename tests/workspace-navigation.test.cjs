const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const vm = require('node:vm');
const ts = require('typescript');

function harness({ reduced = false, supported = true, pathname = '/', canGoBack = false } = {}) {
  const callbacks = [], calls = [], events = {};
  const router = { canGoBack: () => canGoBack, push: (...args) => { calls.push(['push', ...args]); window.location.pathname = typeof args[0] === 'string' ? args[0].split('?')[0] : args[0].pathname; }, replace: (...args) => calls.push(['replace', ...args]), back: () => calls.push(['back']) };
  const window = { location: { pathname }, matchMedia: () => ({ matches: reduced }), addEventListener: (name, fn) => { events[name] = fn; } };
  const document = { documentElement: { dataset: {} } };
  if (supported) document.startViewTransition = callback => {
    callbacks.push(callback);
    return { skipTransition() {}, finished: Promise.resolve() };
  };
  const context = { exports: {}, document, window, require: name => {
    if (name === 'expo-router') return { useRouter: () => router };
    if (name === 'react') return { useMemo: fn => fn() };
    if (name === 'react-dom') return { flushSync: fn => fn() };
    if (name === './navigation-guard') return { requestNavigation: fn => fn() };
    if (name === './morphing-page-transition') return { runMorphNavigation: fn => fn() };
    return {};
  } };
  vm.runInNewContext(ts.transpileModule(fs.readFileSync('src/components/power/use-motion-router.web.ts', 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText, context);
  return { api: context.exports, callbacks, calls, document, events };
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

test('returning from Controls restores the existing map route instead of replacing its selection state', () => {
  for (const reduced of [false, true]) {
    const h = harness({ canGoBack: true, reduced });
    const router = h.api.useRouter();
    router.push('/devices/detail?id=laptop');
    router.replace('/');
    assert.deepEqual(h.calls, [['push', '/devices/detail?id=laptop'], ['back']]);
  }
});

test('a direct detail link without an opening route uses its normal fallback', () => {
  const h = harness({ pathname: '/devices/detail', canGoBack: true });
  h.api.useRouter().replace('/');
  assert.deepEqual(h.calls, [['replace', '/']]);
});

test('browser history changes only visual direction and does not enqueue navigation', () => {
  const h = harness();
  h.api.useRouter().push('/terminal');
  h.events.popstate();
  assert.deepEqual(h.calls, [['push', '/terminal']]);
  assert.equal(h.callbacks.length, 0);
  assert.equal(h.document.documentElement.dataset.routeDirection, 'history');
  assert.equal(h.document.documentElement.dataset.snapshotTransition, undefined);
});

test('transition setup failures still commit once, including a failure after update', () => {
  for (const after of [false, true]) {
    const h = harness();
    h.document.startViewTransition = callback => { if (after) callback(); throw new Error('unavailable'); };
    h.api.transitionScene(() => h.api.useRouter().push('/settings'));
    assert.deepEqual(h.calls, [['push', '/settings']]);
    assert.equal(h.document.documentElement.dataset.snapshotTransition, undefined);
  }
});

test('editor routes use their own sheet entrance instead of a second snapshot', () => {
  for (const pathname of ['/devices/add', '/devices/edit', '/devices/pair', '/schedules/edit']) {
    const h = harness();
    const destination = { pathname, params: { id: 'device' } };
    h.api.useRouter().push(destination);
    assert.deepEqual(h.calls, [['push', destination]]);
    assert.equal(h.callbacks.length, 0);
  }
});
