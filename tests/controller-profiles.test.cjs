const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const vm = require('node:vm');
const ts = require('typescript');
const api = { exports: {} };
vm.runInNewContext(ts.transpileModule(fs.readFileSync('src/domain/controller-profiles.ts', 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText, api);
const config = { schemaVersion: 1, devices: [
  { id: 'a', controller: {}, controllerId: 'a' }, { id: 'laptop', controller: null, controllerId: 'a' },
  { id: 'b', controller: {}, controllerId: 'b' }, { id: 'desktop', controller: null, controllerId: 'b' },
  { id: 'unassigned', controller: null, controllerId: null },
], connections: [{ controllerId: 'a', baseUrl: 'https://a.example' }, { controllerId: 'b', baseUrl: 'https://b.example' }] };
test('each controller profile contains only its own devices and connection', () => {
  const a = api.exports.profileConfiguration(config, 'a');
  assert.deepEqual(Array.from(a.devices, device => device.id), ['a', 'laptop']);
  assert.deepEqual(Array.from(a.connections, connection => connection.controllerId), ['a']);
  const b = api.exports.profileConfiguration(config, 'b');
  assert.deepEqual(Array.from(b.devices, device => device.id), ['b', 'desktop']);
  assert.equal(config.devices.length, 5);
  assert.equal(config.connections.length, 2);
});
test('no profile, removed profile, and managed-device IDs expose no profile devices', () => {
  for (const id of [null, 'removed', 'laptop']) {
    const result = api.exports.profileConfiguration(config, id);
    assert.equal(result.devices.length, 0);
    assert.equal(result.connections.length, 0);
  }
});
