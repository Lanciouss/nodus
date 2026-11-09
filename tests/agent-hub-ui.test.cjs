const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const vm = require('node:vm');
const ts = require('typescript');
function load(path) {
  const scope = { exports: {}, process: { env: {} }, Set, Map, URL, TextDecoder };
  vm.runInNewContext(ts.transpileModule(fs.readFileSync(path, 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText, scope);
  return scope.exports;
}
const hub = load('src/data/agent-hub.ts');
const cases = Object.values(JSON.parse(fs.readFileSync('docs/api/agent-hub-v1.fixtures.json')).cases);
test('all published Hub wire fixtures parse, without raw private fields', () => {
  for (const fixture of cases) {
    const overview = hub.parseHubOverview({ ...fixture.overview, rawTerminal: 'excluded' });
    assert.equal(overview.rawTerminal, undefined);
    assert.equal(hub.parseHubEvents(fixture.events).events.length, fixture.events.events.length);
  }
});
test('malformed Hub counts, identifiers, capabilities and oversized inventory are refused', () => {
  const valid = cases.find(c => c.overview.sessions.length).overview;
  for (const change of [{ schemaVersion: 2 }, { generation: 'bad' }, { counts: { ...valid.counts, total: 999 } }, { sessions: [...valid.sessions, ...valid.sessions] }, { hostLabel: '\nprivate' }, { capabilities: { ...valid.capabilities, send: true } }]) assert.throws(() => hub.parseHubOverview({ ...valid, ...change }));
});
test('generation changes/reset replace activity, caught-up polls retain bounded deduplicated history', () => {
  const fixture = cases.find(c => c.events.events.length > 1).events;
  const first = hub.parseHubEvents(fixture);
  const repeat = hub.mergeHubEvents(first, { ...first, reset: false });
  assert.equal(repeat.events.length, first.events.length);
  assert.equal(hub.mergeHubEvents(first, { ...first, reset: true, events: [] }).events.length, 0);
  assert.equal(hub.mergeHubEvents(first, { ...first, reset: false, generation: first.generation === 'f'.repeat(32) ? 'a'.repeat(32) : 'f'.repeat(32), events: [] }).events.length, 0);
  const bad = JSON.parse(JSON.stringify(fixture)); bad.events[1].cursor = bad.events[0].cursor;
  assert.throws(() => hub.parseHubEvents(bad));
});
test('optional Hub feature defaults off', () => assert.equal(hub.agentHubEnabled, false));
test('controller origin binding keeps profile, target and server identity namespaces separate', () => {
  const owner = { baseUrl: 'https://fixture.example.ts.net:8444', controllerId: 'server-identity' };
  const device = { id: 'controller-local-profile', remoteId: 'server', controller: {}, controllerId: 'controller-local-profile' };
  assert.equal(hub.hubOwnerMatchesDevice(owner, device, owner.baseUrl), true);
  assert.equal(hub.hubOwnerMatchesDevice(owner, device, 'https://other.example.ts.net:8444'), false);
  assert.equal(hub.hubOwnerMatchesDevice(owner, { ...device, controller: null }, owner.baseUrl), false);
  assert.equal(hub.hubOwnerMatchesDevice(null, device, owner.baseUrl), false);
});
const reminders = load('src/domain/prompt-reminders.ts');
test('review reminders preserve text only within strict size/count/type limits', () => {
  const item = { id: 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', title: 'Review fixture', prompt: 'Review the selected session before continuing.', dueAt: 1800000000000, reviewed: false };
  assert.equal(reminders.parsePromptReminders(JSON.stringify([item]))[0].prompt, item.prompt);
  for (const value of [[{ ...item, dueAt: 'later' }], [{ ...item, prompt: 'x'.repeat(4001) }], [item, item], Array(17).fill(item), {}]) assert.throws(() => reminders.parsePromptReminders(JSON.stringify(value)));
});
test('review time rejects impossible dates instead of silently moving the reminder', () => {
  assert.equal(reminders.reviewTime('2026-02-31T09:00'), null);
  assert.equal(reminders.reviewTime('2026-11-09T25:00'), null);
  assert.equal(reminders.reviewTime('later'), null);
  assert.ok(Number.isFinite(reminders.reviewTime('2026-11-11T09:00')));
});
test('a transient failure on a new owner/controller never relabels old metadata as current', async () => {
  for (const previousIdentity of ['other-controller:previous-token:https://old.example', 'controller:token:https://current.example']) {
    let state = { identity: previousIdentity, overview: { privateMarker: true }, activity: { privateMarker: true }, loading: false, denied: false, error: '' }, effect;
    const owner = { baseUrl: 'https://current.example', controllerId: 'api-identity', tokenId: 'token' };
    const scope = { exports: {}, AbortController, clearTimeout, setTimeout: () => 1, document: { visibilityState: 'visible', addEventListener() {}, removeEventListener() {} }, require: name => {
      if (name === 'react') return { useCallback: fn => fn, useEffect: fn => { effect = fn; }, useState: value => typeof value === 'object' ? [state, next => { state = typeof next === 'function' ? next(state) : next; }] : [typeof value === 'boolean' ? true : value, () => {}] };
      if (name === 'expo-router') return { useFocusEffect() {} };
      if (name === 'react-native') return { Platform: { OS: 'web' }, AppState: { currentState: 'active', addEventListener: () => ({ remove() {} }) } };
      if (name === './owner-context') return { useOwnerAccount: () => ({ session: owner, ready: true }) };
      if (name === './configuration-context') return { useDeviceConfiguration: () => ({ config: { devices: [{ id: 'controller', controller: {} }], connections: [{ controllerId: 'controller', baseUrl: owner.baseUrl }] } }) };
      if (name === './agent-hub') return { ...hub, agentHubEnabled: true, requestHub: async () => { throw new Error('Fixture connection failure'); } };
      throw new Error(name);
    } };
    vm.runInNewContext(ts.transpileModule(fs.readFileSync('src/data/use-agent-hub.ts', 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText, scope);
    scope.exports.useAgentHub('controller', true); const cleanup = effect(); await new Promise(setImmediate); cleanup();
    assert.equal(state.identity, 'controller:token:https://current.example');
    assert.equal(!!state.overview, previousIdentity === state.identity);
    assert.equal(!!state.activity, previousIdentity === state.identity);
  }
});
