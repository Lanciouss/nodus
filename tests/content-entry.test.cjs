const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const vm = require('node:vm');
const ts = require('typescript');

function harness() {
  const runs = [], refs = [];
  let index = 0, effect, cleanup, reduced = false;
  const document = { documentElement: { dataset: {} }, visibilityState: 'visible' };
  const node = { animate: (frames, options) => {
    const run = { frames, options, cancelled: false };
    runs.push(run);
    return { finished: Promise.resolve(), cancel: () => { run.cancelled = true; } };
  } };
  const context = { exports: {}, document, window: { matchMedia: () => ({ matches: reduced }) }, require: name => {
    if (name === 'react') return { useRef: initial => refs[index++] ??= { current: initial }, useLayoutEffect: fn => { effect = fn; }, useSyncExternalStore: (_subscribe, snapshot) => snapshot() };
    if (name === '@/theme/ui-preferences') return { useUIPreferences: () => ({ preferences: { reduceMotion: reduced } }) };
    if (name === '@/theme/tokens') return { tokens: { motion: { duration: { base: 240, fast: 160 } } } };
    return {};
  } };
  vm.runInNewContext(ts.transpileModule(fs.readFileSync('src/components/power/content-entry.web.ts', 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText, context);
  function render(key, active = true, options) {
    index = 0;
    const ref = context.exports.useContentEntry(key, active, options);
    ref.current = node;
    cleanup?.(); cleanup = effect();
  }
  return { api: context.exports, runs, document, node, render, reduce: () => { reduced = true; } };
}

test('returning to a retained scene animates without remounting it', () => {
  const h = harness();
  h.render('terminal-1', true);
  h.render('terminal-1', false);
  assert.equal(h.runs[0].cancelled, true);
  h.render('terminal-1', true);
  assert.equal(h.runs.length, 2);
  assert.equal(h.runs[1].options.duration, 160);
});

test('dialog steps animate internally but do not stack an entry on opening', () => {
  const h = harness(), options = { animateOnActivation: false };
  h.render('Notifications', false, options);
  h.render('Notifications', true, options);
  assert.equal(h.runs.length, 0);
  h.render('ntfy setup', true, options);
  assert.equal(h.runs.length, 1);
  h.render('Notifications', false, options);
  assert.equal(h.runs[0].cancelled, true);
});

test('reduced motion cancels an in-flight entry and does not start another', () => {
  const h = harness();
  h.render('/settings', true, { kind: 'page' });
  h.reduce(); h.render('/settings', true, { kind: 'page' });
  assert.equal(h.runs[0].cancelled, true);
  assert.equal(h.runs.length, 1);
  h.render('/terminal', true, { kind: 'page' });
  assert.equal(h.runs.length, 1);
});

test('fallback entries defer to a running snapshot or button morph', () => {
  for (const key of ['snapshotTransition', 'morphing']) {
    const h = harness(); h.document.documentElement.dataset[key] = 'true';
    h.render('/settings');
    assert.equal(h.runs.length, 0);
  }
});

test('back uses reverse travel and unclassified history uses only a fade', () => {
  const h = harness();
  h.document.documentElement.dataset.routeDirection = 'back';
  h.api.animateContentEntry(h.node, false, 'page');
  assert.equal(h.runs[0].frames[0].transform, 'translateX(-12px)');
  h.document.documentElement.dataset.routeDirection = 'history';
  h.api.animateContentEntry(h.node, false, 'page');
  assert.equal(h.runs[1].frames[0].transform, 'translateX(0px)');
});
