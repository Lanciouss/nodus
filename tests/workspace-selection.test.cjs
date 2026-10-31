const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const vm = require('node:vm');
const ts = require('typescript');

test('map selection survives remounts, stays profile scoped and falls back when a device is removed', () => {
  const context = { exports: {} };
  vm.runInNewContext(ts.transpileModule(fs.readFileSync('src/components/workspace/workspace-selection.ts', 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText, context);
  const api = context.exports;
  const config = { connections: [{ controllerId: 'hub', baseUrl: 'https://one.example.test' }], devices: [{ id: 'hub' }, { id: 'laptop' }] };
  api.rememberWorkspaceSelection(api.workspaceSelectionKey(config), 'laptop');
  assert.equal(api.restoredWorkspaceSelection(config), 'laptop');
  const other = { ...config, connections: [{ controllerId: 'hub', baseUrl: 'https://two.example.test' }] };
  assert.equal(api.restoredWorkspaceSelection(other), 'hub');
  assert.equal(api.restoredWorkspaceSelection({ ...config, devices: [{ id: 'hub' }] }), 'hub');
  assert.equal(api.restoredWorkspaceSelection({ ...config, devices: [] }), undefined);
  for (let i = 0; i < 16; i++) api.rememberWorkspaceSelection(String(i), 'laptop');
  assert.equal(api.restoredWorkspaceSelection(config), 'hub');
});
