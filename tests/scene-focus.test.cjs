const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const vm = require('node:vm');
const ts = require('typescript');

test('delayed scene focus never takes focus from a control or an open dialog', () => {
  let count = 0, dialog = false;
  const body = {};
  const button = { isConnected: true, closest: () => null };
  const document = { body, activeElement: body,
    getElementById: () => ({ focus: () => { count++; } }),
    querySelector: () => dialog ? {} : null,
  };
  const scope = { exports: {}, document, require: () => ({ Platform: { OS: 'web' } }) };
  vm.runInNewContext(ts.transpileModule(fs.readFileSync('src/components/power/focus-visible.ts', 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS },
  }).outputText, scope);
  scope.exports.focusSceneIfUnclaimed();
  assert.equal(count, 1);
  document.activeElement = button;
  scope.exports.focusSceneIfUnclaimed();
  assert.equal(count, 1, 'a newly pressed control retains focus');
  document.activeElement = body; dialog = true;
  scope.exports.focusSceneIfUnclaimed();
  assert.equal(count, 1, 'a dialog retains focus');
  dialog = false; document.activeElement = { isConnected: true, closest: () => ({}) };
  scope.exports.focusSceneIfUnclaimed();
  assert.equal(count, 2, 'focus can leave a retained hidden screen');
});
