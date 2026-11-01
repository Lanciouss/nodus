const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const vm = require('node:vm');
const ts = require('typescript');

function load(path, requireMock, globals = {}) {
  const context = { exports: {}, require: name => name === '@/theme/tokens'
    ? load('src/theme/tokens.ts', dependency => dependency === './typography' ? load('src/theme/typography.ts', () => ({})) : {})
    : requireMock(name), Error, TypeError, ...globals };
  vm.runInNewContext(ts.transpileModule(fs.readFileSync(path, 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX } }).outputText, context);
  return context.exports;
}

test('presentation preferences restore only supported values and reject damaged storage', () => {
  const api = load('src/theme/ui-preferences.tsx', name => name === 'react' ? { createContext: () => ({}) } : {});
  assert.equal(api.parseUIPreferences(null).fluidBackground, true);
  assert.equal(api.parseUIPreferences(null).reduceMotion, false);
  assert.deepEqual(JSON.parse(JSON.stringify(api.parseUIPreferences('{"reduceMotion":true,"fluidBackground":false,"extra":1}'))), { reduceMotion: true, fluidBackground: false, contrast: 'low' });
  assert.equal(api.parseUIPreferences('{"reduceMotion":false,"fluidBackground":true,"contrast":"high"}').contrast, 'high');
  for (const raw of ['{', 'null', '{}', '{"reduceMotion":"yes","fluidBackground":true}']) assert.throws(() => api.parseUIPreferences(raw));
});

test('older status responses cannot replace a newer refresh or clear its loading state', async () => {
  const states = [], requests = []; let index = 0;
  const api = load('src/data/use-remote-device.ts', name => {
    if (name === 'react') return {
      useRef: value => ({ current: value }), useCallback: fn => fn, useEffect: () => {},
      useState: value => { const at = index++; states[at] = value; return [value, next => { states[at] = typeof next === 'function' ? next(states[at]) : next; }]; },
    };
    if (name === './controller-api') return {
      controllerFor: () => ({ controller: { id: 'controller' }, baseUrl: 'https://controller.example.test', remoteId: 'target' }),
      activePairing: async () => ({}), readRemoteStatus: () => new Promise((resolve, reject) => requests.push({ resolve, reject })),
    };
    if (name === './controller-error') return { controllerErrorMessage: () => 'Error' };
    return {};
  });
  const remote = api.useRemoteDevice({}, {});
  const older = remote.refresh(); await new Promise(setImmediate);
  const newer = remote.refresh(); await new Promise(setImmediate);
  requests[0].resolve({ id: 'target', observedAt: 'older', reachability: 'reachable' });
  assert.equal(await older, false);
  assert.equal(states[1], true);
  requests[1].resolve({ id: 'target', observedAt: 'newer', reachability: 'reachable' });
  assert.equal(await newer, true);
  assert.equal(states[0].observedAt, 'newer');
  assert.equal(states[1], false);
  assert.equal(states[2], null);
});

test('navigation animates ordinary clicks while preserving modified clicks and current-page links', () => {
  const calls = [];
  const api = load('src/components/power/motion-link.tsx', name => {
    if (name === 'expo-router') return { Link: 'Link' };
    if (name === 'react-native') return { Platform: { OS: 'web' } };
    if (name === './use-motion-router') return { useRouter: () => ({ push: href => calls.push(href) }) };
    if (name === 'react/jsx-runtime') return { jsx: (type, props) => ({ type, props }) };
    return {};
  });
  let prevented = false;
  const link = api.MotionLink({ href: '/settings' });
  link.props.onPress({ nativeEvent: { button: 0 }, preventDefault: () => { prevented = true; } });
  assert.equal(prevented, true);
  assert.deepEqual(calls, ['/settings']);
  prevented = false;
  link.props.onPress({ nativeEvent: { button: 0, ctrlKey: true }, preventDefault: () => { prevented = true; } });
  assert.equal(prevented, false);
  assert.equal(calls.length, 1);
  api.MotionLink({ href: '/settings', current: true }).props.onPress({ nativeEvent: { button: 0 }, preventDefault() {} });
  assert.equal(calls.length, 1);
});

test('Safari load failures and request timeouts offer an actionable connection recovery', () => {
  const api = load('src/data/controller-error.ts', () => ({ ControllerError: class extends Error {} }));
  const network = api.controllerErrorMessage(new TypeError('Load failed'), 'Fallback');
  assert.match(network, /Check Tailscale and the controller address/);
  assert.doesNotMatch(network, /Load failed/);
  const timeout = new Error('Timeout'); timeout.name = 'AbortError';
  assert.match(api.controllerErrorMessage(timeout, 'Fallback'), /took too long.*Check Tailscale/);
});

function terminalHarness() {
  const states = []; let index = 0, cleanup, resolveRead, signal;
  const api = load('src/components/terminal/terminal-session-panel.tsx', name => {
    if (name === 'react') return {
      useRef: value => ({ current: value }), useCallback: fn => fn,
      useEffect: fn => { const next = fn(); if (typeof next === 'function') cleanup = next; },
      useState: value => { const at = index++; states[at] = value; return [states[at], next => { states[at] = next; }]; },
    };
    if (name === 'expo-router') return { useLocalSearchParams: () => ({ id: 'device' }), useFocusEffect: fn => { focus = fn; } };
    if (name === 'react-native') return { Platform: { OS: 'web' }, View: 'View', ScrollView: 'ScrollView', Text: 'Text' };
    if (name === '@/components/power/use-motion-router') return { useRouter: () => ({}), transitionScene: fn => fn() };
    if (name === '@/theme/theme-context') return { usePowerTheme: () => ({ theme: {} }) };
    if (name === '@/data/configuration-context') return { useDeviceConfiguration: () => ({ config: { devices: [{ id: 'device', name: 'Example device' }] } }) };
    if (name === '@/data/controller-api') return { controllerFor: () => ({ controller: { id: 'controller' }, baseUrl: 'https://controller.example.test', remoteId: 'target' }), activePairing: async () => ({ baseUrl: 'https://controller.example.test' }) };
    if (name === 'react/jsx-runtime') return { jsx: (type, props) => ({ type, props }), jsxs: (type, props) => ({ type, props }) };
    if (name.endsWith('settings-ui')) return { Action: 'Action' };
    return {};
  }, { URL, AbortController, setTimeout, clearTimeout, window: { location: { origin: 'https://controller.example.test' } }, fetch: (_url, options) => { signal = options.signal; return new Promise(resolve => { resolveRead = resolve; }); } });
  const tree = api.default({ deviceId: 'device', active: true, onLiveChange() {} });
  function find(node) {
    if (!node || typeof node !== 'object') return null;
    if (node.props?.label === 'Review connection') return node;
    for (const child of [node.props?.children].flat(Infinity)) { const found = find(child); if (found) return found; }
    return null;
  }
  return { states, blur: cleanup, review: () => find(tree).props.onPress(), finish: () => resolveRead({ ok: true, json: async () => ({ destination: 'Example shell' }) }), signal: () => signal };
}

test('leaving the terminal workspace removes all retained session panes', () => {
  const states = []; let index = 0, blur;
  const api = load('src/components/terminal/terminal-workspace.tsx', name => {
    if (name === 'react') return { useId: () => 'tabs', useRef: value => ({ current: value }), useCallback: fn => fn, useState: value => { const at = index++; states[at] = typeof value === 'function' ? value() : value; return [states[at], next => { states[at] = next; }]; } };
    if (name === 'expo-router') return { useFocusEffect: fn => { blur = fn(); } };
    if (name === 'react-native') return { Platform: { OS: 'web' } };
    if (name === '@/data/configuration-context') return { useDeviceConfiguration: () => ({ config: { devices: [] } }) };
    if (name === '@/data/controller-profiles') return { useControllerProfiles: () => ({ selectedId: 'controller' }), profileConfiguration: config => config };
    if (name === '@/theme/theme-context') return { usePowerTheme: () => ({ theme: {} }) };
    if (name === './use-terminal-exit') return { useTerminalExit: () => ({ confirming: false, stay() {}, leave() {} }) };
    if (name === '@/components/power/content-entry') return { useContentEntry: () => ({ current: null }) };
    if (name === 'react/jsx-runtime') return { jsx: (type, props) => ({ type, props }), jsxs: (type, props) => ({ type, props }) };
    return {};
  });
  api.TerminalWorkspace({ initialDeviceId: 'device' });
  assert.equal(states[0].length, 1);
  blur();
  assert.equal(states[0].length, 0);
  assert.equal(states[1], '');
});

test('a terminal review arriving after navigation cannot reopen the old destination', async () => {
  const h = terminalHarness(); h.review(); await new Promise(setImmediate);
  h.blur(); assert.equal(h.signal().aborted, true);
  h.finish(); await new Promise(setImmediate);
  assert.equal(h.states[0], null);
  assert.equal(h.states[1], null);
});
