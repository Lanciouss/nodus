const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const ts = require('typescript');
const transpile = path => ts.transpileModule(fs.readFileSync(path, 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText;
const apiScope = { exports: {}, Set, URL, TextDecoder, Date };
vm.runInNewContext(transpile('src/data/ai-control.ts'), apiScope);
const api = apiScope.exports;
const deferred = () => { let resolve, reject; const promise = new Promise((a, b) => { resolve = a; reject = b; }); return { promise, resolve, reject }; };
function harness() {
  const slots = [], effects = [], pending = [], listeners = {}, calls = [];
  let cursor = 0, dirty = false, current, focused = true;
  const device = { id: 'hub', revision: 1, controllerId: 'hub', controller: {} };
  const config = { devices: [device], connections: [{ controllerId: 'hub', baseUrl: 'https://fixture.example' }] };
  const owner = { ready: true, session: { baseUrl: 'https://fixture.example', tokenId: 'owner-1', controllerId: 'api-id', token: 'fixture-only' }, document: { workspace: { revision: 1, configuration: config } } };
  const connections = { schemaVersion: 1, controllerId: 'api-id', enabled: true, connections: [{ id: 'hermes', installationId: 'install', controllerId: 'api-id', deviceId: 'hub', tool: 'hermes', connection: 'available', capabilities: { messages: true, images: false, reply: false, approve: false }, consent: { revision: 0, messages: false, images: false, scope: 'future-only' }, captureActive: false }] };
  const reviews = { schemaVersion: 1, controllerId: 'api-id', records: [] };
  let request = async (_owner, route, _signal, parse) => parse(route.startsWith('/v1/ai-connections') ? connections : reviews);
  const equal = (a, b) => a && b && a.length === b.length && a.every((v, i) => v === b[i]);
  const react = {
    useRef(value) { const n = cursor++; return slots[n] ??= { current: value }; },
    useState(value) { const n = cursor++; if (!slots[n]) slots[n] = { value: typeof value === 'function' ? value() : value }; return [slots[n].value, next => { const value = typeof next === 'function' ? next(slots[n].value) : next; if (value !== slots[n].value) { slots[n].value = value; dirty = true; } }]; },
    useCallback(fn, deps) { const n = cursor++; if (!slots[n] || !equal(slots[n].deps, deps)) slots[n] = { value: fn, deps }; return slots[n].value; },
    useEffect(fn, deps) { const n = cursor++; if (!effects[n] || !equal(effects[n].deps, deps)) { const old = effects[n]; effects[n] = { deps, cleanup: old?.cleanup }; pending.push(() => { effects[n].cleanup?.(); effects[n].cleanup = fn(); }); } },
  };
  const ctx = { exports: {}, AbortController, Promise, setTimeout: () => 1, clearTimeout() {}, document: { visibilityState: 'visible', addEventListener: (name, callback) => { listeners[name] = callback; }, removeEventListener: name => { delete listeners[name]; } }, require(name) {
    if (name === 'react') return react;
    if (name === 'expo-router') return { useFocusEffect: callback => react.useEffect(() => focused ? callback() : undefined, [callback, focused]) };
    if (name === 'react-native') return { Platform: { OS: 'web' } };
    if (name === './owner-context') return { useOwnerAccount: () => owner };
    if (name === './configuration-context') return { useDeviceConfiguration: () => ({ config }) };
    if (name === './agent-hub') return { agentHubEnabled: true };
    if (name === './ai-control') return { ...api, requestAi: (...args) => { calls.push(args); return request(...args); } };
    throw Error(name);
  } };
  vm.runInNewContext(transpile('src/data/use-ai-control.ts'), ctx);
  function render() { cursor = 0; dirty = false; current = ctx.exports.useAiControl('hub'); for (const fn of pending.splice(0)) fn(); }
  async function settle() { for (let i = 0; i < 10; i++) { await new Promise(setImmediate); if (dirty) render(); } return current; }
  render();
  return { owner, device, config, calls, connections, reviews, ctx, listeners, render, settle,
    get value() { return current; }, setRequest: fn => { request = fn; }, blur: () => { focused = false; render(); },
    dispose: () => effects.forEach(e => e?.cleanup?.()),
  };
}
const draft = { id: 'intent-1', deviceId: 'hub', deviceRevision: 1, workspaceRevision: 1, dueAt: 1800000000000, prompt: 'Fixture review only' };
test('retained owner/workspace callbacks and foreign-device intents cannot issue POSTs', async () => {
  const h = harness(); await h.settle(); const old = h.value;
  const before = h.calls.length;
  h.owner.session = { ...h.owner.session, tokenId: 'owner-2' }; h.render();
  assert.equal(await old.create(draft), false);
  assert.equal(h.calls.slice(before).filter(c => c[4]).length, 0);
  await h.settle();
  assert.equal(await h.value.create({ ...draft, deviceId: 'foreign' }), false);
  assert.equal(await h.value.create({ ...draft, workspaceRevision: 0 }), false);
  h.dispose();
});
test('mutation owner denial wins over late pre-denial reads even if transport ignores abort', async () => {
  const h = harness(); await h.settle(); const late = [];
  h.setRequest(async (_owner, route, _signal, parse, body) => {
    if (body) throw new api.AiRequestError(401, 'owner_required', 'Sign in.');
    const d = deferred(); late.push(() => d.resolve(parse(route.includes('connections') ? h.connections : h.reviews))); return d.promise;
  });
  h.value.refresh(); h.render(); await h.settle();
  assert.equal(late.length, 2);
  assert.equal(await h.value.create(draft), false); await h.settle();
  late.forEach(resolve => resolve()); await h.settle();
  assert.equal(h.value.denied, true); assert.equal(h.value.connections, null); assert.equal(h.value.reviews, null);
  h.dispose();
});
test('a 409 refreshes observations once without replaying or revising the mutation', async () => {
  const h = harness(); await h.settle(); let posts = 0;
  h.setRequest(async (_owner, route, _signal, parse, body) => {
    if (body) { posts++; throw new api.AiRequestError(409, 'device_changed', 'Review again.'); }
    return parse(route.includes('connections') ? h.connections : h.reviews);
  });
  assert.equal(await h.value.create(draft), false); await h.settle();
  assert.equal(posts, 1); assert.ok(h.value.reviews); assert.match(h.value.notice, /Review again/);
  h.dispose();
});
test('explicit refresh after 503 permits same-intent retry without auto-submission', async () => {
  const h = harness(); await h.settle(); const submitted = [], pendingReads = [];
  let holdReads = true;
  h.setRequest(async (_owner, route, _signal, parse, body) => {
    if (body) { submitted.push({ ...body }); if (submitted.length === 1) throw new api.AiRequestError(503, 'review_unavailable', 'Retry.'); return parse({ schemaVersion: 1, controllerId: 'api-id', record: { ...body, state: 'scheduled' } }); }
    if (holdReads) { const d = deferred(); pendingReads.push(() => d.resolve(parse(route.includes('connections') ? h.connections : h.reviews))); return d.promise; }
    return parse(route.includes('connections') ? h.connections : h.reviews);
  });
  h.value.refresh(); h.render(); await h.settle(); assert.equal(h.value.loading, true);
  assert.equal(await h.value.create(draft), false); await h.settle(); assert.equal(submitted.length, 1);
  assert.equal(h.value.loading, false); assert.equal(h.value.busy, false);
  pendingReads.forEach(resolve => resolve()); holdReads = false;
  h.value.refresh(); h.render(); await h.settle(); assert.equal(submitted.length, 1);
  assert.equal(await h.value.create(draft), true); await h.settle(); assert.deepEqual(submitted[0], submitted[1]);
  h.dispose();
});
test('same-ID rebind and double presses cannot authorize another device or duplicate a mutation', async () => {
  const h = harness(); await h.settle();
  h.connections.connections[0] = { ...h.connections.connections[0], deviceId: 'other', consent: { revision: 1, messages: false, images: false, scope: 'future-only' } };
  h.value.refresh(); h.render(); await h.settle();
  assert.equal(await h.value.consent('hermes', { expectedRevision: 1, installationId: 'install', messages: true, images: false, scope: 'future-only' }), false);
  const d = deferred(); let posts = 0;
  h.setRequest(async (_o, _r, _s, parse, body) => { posts++; await d.promise; return parse({ schemaVersion: 1, controllerId: 'api-id', record: { ...body, state: 'scheduled' } }); });
  const first = h.value.create(draft); assert.equal(await h.value.create(draft), false); d.resolve(); assert.equal(await first, true); assert.equal(posts, 1);
  h.dispose();
});
test('route blur aborts outstanding work and ignores stale read publication', async () => {
  const h = harness(); await h.settle(); const late = [], signals = [];
  h.setRequest(async (_o, route, signal, parse) => { signals.push(signal); const d = deferred(); late.push(() => d.resolve(parse(route.includes('connections') ? h.connections : h.reviews))); return d.promise; });
  h.value.refresh(); h.render(); await h.settle();
  h.blur(); await h.settle(); late.forEach(fn => fn()); await h.settle();
  assert.ok(signals.every(s => s.aborted)); assert.equal(h.value.connections, null);
  assert.equal(await h.value.create(draft), false); h.dispose();
});
test('hide/show cancels old reads and only publishes the latest visible observation', async () => {
  const h = harness(); await h.settle(); const late = [], signals = [];
  let sequence = 0;
  h.setRequest(async (_o, route, signal, parse) => {
    signals.push(signal); const n = ++sequence;
    const snapshot = route.includes('connections') ? { ...h.connections, connections: [{ ...h.connections.connections[0], consent: { ...h.connections.connections[0].consent, revision: n } }] } : h.reviews;
    const d = deferred(); late.push(() => d.resolve(parse(snapshot))); return d.promise;
  });
  h.value.refresh(); h.render(); await h.settle();
  h.ctx.document.visibilityState = 'hidden'; h.listeners.visibilitychange();
  assert.ok(signals.every(s => s.aborted));
  h.ctx.document.visibilityState = 'visible'; h.listeners.visibilitychange(); await h.settle();
  assert.equal(late.length, 4);
  late.slice(0, 2).forEach(fn => fn()); await h.settle();
  assert.equal(h.value.connections.connections[0].consent.revision, 0);
  late.slice(2).forEach(fn => fn()); await h.settle();
  assert.equal(h.value.connections.connections[0].consent.revision, 3); h.dispose();
});
