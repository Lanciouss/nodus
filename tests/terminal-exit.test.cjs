const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const vm = require('node:vm');
const ts = require('typescript');

function load(file, dependencies) {
  const context = { exports: {}, ...dependencies };
  vm.runInNewContext(ts.transpileModule(fs.readFileSync(file, 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText, context);
  return context.exports;
}
function harness() {
  const slots = [], effects = [], focused = [], listeners = {}, events = {}, calls = [];
  let cursor = 0;
  const react = {
    useRef(value) { const i = cursor++; return slots[i] ??= { current: value }; },
    useState(value) { const i = cursor++; slots[i] ??= { value }; return [slots[i].value, next => { slots[i].value = next; }]; },
    useCallback(fn) { return fn; },
    useEffect(fn, deps) {
      const i = cursor++, old = slots[i];
      if (!old || deps.some((v, j) => !Object.is(v, old.deps[j]))) effects.push(() => { old?.cleanup?.(); slots[i] = { deps, cleanup: fn() }; });
    },
  };
  react.useLayoutEffect = react.useEffect;
  const guard = load('src/components/power/navigation-guard.ts');
  const navigation = {
    addListener(name, fn) { listeners[name] = fn; return () => delete listeners[name]; },
    dispatch(action) { const event = { data: { action }, preventDefault() { this.blocked = true; } }; listeners.beforeRemove?.(event); if (!event.blocked) calls.push(action); },
  };
  const api = load('src/components/terminal/use-terminal-exit.ts', {
    window: { addEventListener: (name, fn) => { events[name] = fn; }, removeEventListener: name => delete events[name] },
    require(name) {
      if (name === 'react') return react;
      if (name === 'react-native') return { Platform: { OS: 'web' } };
      if (name === '@/components/power/navigation-guard') return guard;
      if (name === 'expo-router') return { useNavigation: () => navigation, useFocusEffect: fn => { if (!focused.length) focused.push(fn()); } };
      throw Error(name);
    },
  });
  const render = live => { cursor = 0; const result = api.useTerminalExit(live); effects.splice(0).forEach(fn => fn()); return result; };
  const cleanup = () => { focused.forEach(fn => fn()); slots.forEach(s => s?.cleanup?.()); };
  return { render, guard, navigation, calls, events, cleanup };
}

test('Stay blocks route changes without disposing shells; one approved destination runs once', () => {
  const h = harness(); h.render(true);
  h.guard.requestNavigation(() => h.calls.push('settings'));
  assert.equal(h.render(true).confirming, true);
  assert.deepEqual(h.calls, []);
  h.render(true).stay();
  assert.equal(h.render(true).confirming, false);
  h.guard.requestNavigation(() => h.calls.push('devices'));
  h.guard.requestNavigation(() => h.calls.push('late click'));
  h.render(true).leave(); h.render(true).leave();
  assert.deepEqual(h.calls, ['devices']); h.cleanup();
});
test('browser back waits for confirmation and redispatches the original action after approval', () => {
  const h = harness(); h.render(true);
  h.navigation.dispatch({ type: 'GO_BACK' });
  assert.deepEqual(h.calls, []);
  h.render(true).leave();
  assert.equal(h.calls.length, 1); assert.equal(h.calls[0].type, 'GO_BACK'); h.cleanup();
});
test('disconnected workspaces navigate freely and only live shells warn on browser close', () => {
  const h = harness(); h.render(false);
  h.guard.requestNavigation(() => h.calls.push('settings'));
  assert.deepEqual(h.calls, ['settings']); assert.equal(h.events.beforeunload, undefined);
  h.render(true);
  const event = { preventDefault() { this.blocked = true; } };
  h.events.beforeunload(event); assert.equal(event.blocked, true);
  h.render(false); assert.equal(h.events.beforeunload, undefined);
  h.cleanup(); h.guard.requestNavigation(() => h.calls.push('after cleanup'));
  assert.deepEqual(h.calls, ['settings', 'after cleanup']);
});
