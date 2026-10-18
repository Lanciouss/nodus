const { test } = require('node:test');
const assert = require('node:assert/strict');
const ts = require('typescript');
const fs = require('node:fs');
const path = require('node:path');
const cache = new Map();
function source(relative) {
  const file = path.resolve(__dirname, '..', relative);
  if (cache.has(file)) return cache.get(file);
  const module = { exports: {} };
  const code = ts.transpileModule(fs.readFileSync(file, 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText;
  new Function('require', 'module', 'exports', code)((name) => source(path.relative(path.resolve(__dirname, '..'), path.resolve(path.dirname(file), `${name}.ts`))), module, module.exports);
  cache.set(file, module.exports);
  return module.exports;
}
const { newDevice, emptyConfiguration, saveDevice, removeDevice, parseConfiguration, normalizeBaseUrl } = source('src/domain/devices.ts');
const { createConfigurationStore } = source('src/data/configuration-store.ts');
const { displayClock, parseClock, displayOccurrence } = source('src/domain/time.ts');
const controller = (id = 'head') => ({ ...newDevice(id), name: id, controllerId: id, controller: { availability: 'always-on', wakeInstructions: '', sendsWakePackets: true } });
const target = () => ({ ...newDevice('target'), name: 'Target', controllerId: 'head', wake: { method: 'wol', senderId: 'head', mac: 'AA:BB:CC:DD:EE:02', broadcast: '192.168.100.255', port: 9 } });
const pair = () => saveDevice(saveDevice(emptyConfiguration(), controller(), ''), target(), '');

test('new installation stays empty; save, reload, rename and remove preserve identity', () => {
  assert.equal(emptyConfiguration().devices.length, 0);
  let config = parseConfiguration(JSON.stringify(pair()));
  const old = config.devices[1];
  config = saveDevice(config, { ...old, name: 'Renamed', host: 'arch.example.ts.net' }, '');
  assert.equal(config.devices[1].id, old.id);
  assert.throws(() => saveDevice(config, old, ''), /changed/);
  config = removeDevice(config, old.id, 2);
  config = removeDevice(config, 'head', 1);
  assert.deepEqual(config, emptyConfiguration());
});
test('dependencies block controller deletion, role removal and sender removal', () => {
  const config = pair();
  assert.throws(() => removeDevice(config, 'head', 1), /Reassign/);
  assert.throws(() => saveDevice(config, { ...config.devices[0], controller: null, controllerId: null }, ''), /existing controller/);
  assert.throws(() => saveDevice(config, { ...config.devices[0], controller: { ...config.devices[0].controller, sendsWakePackets: false } }, ''), /send wake packets/);
});
test('wake cycles and self-wake are rejected', () => {
  let config = saveDevice(saveDevice(emptyConfiguration(), controller(), ''), controller('other'), '');
  const wake = { ...target().wake, senderId: 'head' };
  assert.throws(() => saveDevice(config, { ...config.devices[0], wake }, ''), /own wake/);
  config = saveDevice(config, { ...config.devices[1], wake }, '');
  assert.throws(() => saveDevice(config, { ...config.devices[0], wake: { ...wake, senderId: 'other' } }, ''), /depend on each other/);
});
test('invalid network settings and credential-bearing URLs are rejected', () => {
  const config = saveDevice(emptyConfiguration(), controller(), '');
  for (const mac of ['FF:FF:FF:FF:FF:FF', '00:00:00:00:00:00', 'oops']) assert.throws(() => saveDevice(config, { ...target(), wake: { ...target().wake, mac } }, ''), /MAC/);
  for (const host of ['http://example.test', '1.2.3.999', 'someone@host', 'host:22']) assert.throws(() => saveDevice(config, { ...target(), host }, ''), /hostname/);
  assert.throws(() => saveDevice(config, { ...target(), wake: { ...target().wake, port: NaN } }, ''), /UDP/);
  for (const url of ['ssh://host', 'https://name:password@host', 'http://host?token=secret', 'http://host/#secret']) assert.throws(() => normalizeBaseUrl(url));
  assert.equal(normalizeBaseUrl('https://controller.example.ts.net/'), 'https://controller.example.ts.net');
});
test('corrupt or future-version data never becomes an empty successful load', async () => {
  for (const raw of ['broken', '{"schemaVersion":2}', '{"schemaVersion":1,"devices":[{}],"connections":[]}']) assert.throws(() => parseConfiguration(raw), /original data/);
  let writes = 0;
  const store = createConfigurationStore({ getItem: async () => 'broken', setItem: async () => { writes++; } });
  await assert.rejects(store.load());
  await assert.rejects(store.update((config) => saveDevice(config, controller(), '')));
  assert.equal(writes, 0);
});
test('storage failure keeps the last acknowledged configuration and permits retry', async () => {
  let raw = null; let fail = true;
  const store = createConfigurationStore({ getItem: async () => raw, setItem: async (_, value) => { if (fail) throw new Error('disk unavailable'); raw = value; } });
  await store.load();
  await assert.rejects(store.update((config) => saveDevice(config, controller(), '')), /unavailable/);
  assert.equal(raw, null);
  fail = false;
  const saved = await store.update((config) => saveDevice(config, controller(), ''));
  assert.equal(saved.devices[0].revision, 1);
});
test('queued writes are serialized without dropping devices', async () => {
  let raw = null;
  const store = createConfigurationStore({ getItem: async () => raw, setItem: async (_, value) => { await new Promise((resolve) => setTimeout(resolve, 2)); raw = value; } });
  await store.load();
  await Promise.all([store.update((config) => saveDevice(config, controller(), '')), store.update((config) => saveDevice(config, controller('other'), ''))]);
  assert.equal(JSON.parse(raw).devices.length, 2);
});
test('backend targets are chosen explicitly and legacy local settings remain readable', () => {
  const first = controller();
  assert.equal(first.remoteId, '');
  const saved = saveDevice(emptyConfiguration(), { ...first, remoteId: 'server' }, 'https://head.example.ts.net');
  assert.equal(parseConfiguration(JSON.stringify(saved)).devices[0].remoteId, 'server');
  const legacy = JSON.parse(JSON.stringify(saved));
  delete legacy.devices[0].remoteId;
  assert.equal(parseConfiguration(JSON.stringify(legacy)).devices[0].remoteId, undefined);
  assert.throws(() => saveDevice(saved, { ...saved.devices[0], remoteId: '../other' }, 'https://head.example.ts.net'), /target/);
});
test('schedule editor converts backend clock values without displaying 24-hour time', () => {
  assert.equal(displayClock('00:05'), '12:05 AM');
  assert.equal(displayClock('23:30'), '11:30 PM');
  assert.equal(parseClock('12:05 AM'), '00:05');
  assert.equal(parseClock('11:30 PM'), '23:30');
  assert.equal(parseClock('23:30'), null);
  assert.match(displayOccurrence('2026-09-25T23:30:00+08:00'), /11:30 PM/);
});
