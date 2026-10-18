const assert = require('node:assert/strict');
const fs = require('node:fs');
const { spawnSync } = require('node:child_process');
const test = require('node:test');
const { patchQueryString } = require('../scripts/patch-query-string.cjs');

test('decoder compatibility patch is exact, repeatable, and rejects changed upstream code', () => {
  const installed = fs.readFileSync(require.resolve('query-string'), 'utf8');
  const original = installed.replace('const { default: decodeComponent }', 'const decodeComponent');
  assert.equal(patchQueryString(original), installed);
  assert.equal(patchQueryString(installed), installed);
  assert.throws(() => patchQueryString(installed + '\n'), /query-string changed/);
  const path = require('node:path');
  const root = fs.mkdtempSync(path.join(require('node:os').tmpdir(), 'decoder-install-'));
  try {
    fs.mkdirSync(path.join(root, 'scripts'));
    fs.mkdirSync(path.join(root, 'node_modules/query-string'), { recursive: true });
    fs.cpSync(path.dirname(require.resolve('decode-uri-component')), path.join(root, 'node_modules/decode-uri-component'), { recursive: true });
    fs.copyFileSync('scripts/patch-query-string.cjs', path.join(root, 'scripts/patch-query-string.cjs'));
    fs.writeFileSync(path.join(root, 'node_modules/query-string/package.json'), JSON.stringify({ version: '7.1.3', main: 'index.js' }));
    const entry = path.join(root, 'node_modules/query-string/index.js');
    fs.writeFileSync(entry, original);
    for (let attempt = 0; attempt < 2; attempt++) {
      const install = spawnSync(process.execPath, ['scripts/patch-query-string.cjs'], { cwd: root, encoding: 'utf8' });
      assert.equal(install.status, 0, install.stderr);
      assert.equal(fs.readFileSync(entry, 'utf8'), installed);
    }
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
});

test('query-string and Expo navigation retain Unicode, spaces, and device parameters', () => {
  const query = require('query-string');
  assert.deepEqual({ ...query.parse('name=Debian+Server&city=Manila&unicode=%E6%97%A5%E6%9C%AC&empty=') }, {
    name: 'Debian Server', city: 'Manila', unicode: '日本', empty: '',
  });
  const { getStateFromPath } = require('expo-router/build/react-navigation/core/getStateFromPath');
  const { getPathFromState } = require('expo-router/build/react-navigation/core/getPathFromState');
  const config = { screens: { Device: 'devices/detail', Schedule: 'schedules/edit', Settings: 'settings' } };
  for (const [name, path] of [['Device', 'devices/detail'], ['Schedule', 'schedules/edit'], ['Settings', 'settings']]) {
    const state = getStateFromPath(`/${path}?id=fixture-hub&name=Debian%20Server`, config);
    assert.equal(state.routes[0].name, name);
    assert.equal(state.routes[0].params.id, 'fixture-hub');
    assert.equal(state.routes[0].params.name, 'Debian Server');
    assert.equal(getStateFromPath(getPathFromState(state, config), config).routes[0].params.id, 'fixture-hub');
  }
});

test('malformed URI decoding completes within a bounded subprocess', () => {
  const result = spawnSync(process.execPath, ['-e', `
    const assert = require('node:assert/strict');
    const query = require('query-string');
    const invalid = '%80'.repeat(8192);
    assert.equal(query.parse('value=' + invalid + '%41').value, invalid + 'A');
    assert.equal(query.parse('value=%GG%').value, '%GG%');
  `], { timeout: 3000, encoding: 'utf8' });
  assert.equal(result.error, undefined);
  assert.equal(result.status, 0, result.stderr);
});

test('shell quoting rejects line breaks after comments and preserves ordinary arguments', () => {
  const quote = require('shell-quote');
  for (const separator of ['\n', '\r', '\u2028', '\u2029']) {
    assert.throws(() => quote.quote([{ comment: 'note' }, `value${separator}printf unexpected`]), /line terminators/);
  }
  const args = ['plain', 'two words', "a'b", '$HOME', ''];
  assert.deepEqual(quote.parse(quote.quote(args)), args);
});

test('source maps preserve normal mappings and reject excessive section offsets', () => {
  const { SourceMapConsumer, SourceMapGenerator } = require('source-map-js');
  const map = new SourceMapGenerator();
  map.addMapping({ generated: { line: 1, column: 0 }, source: 'input.css', original: { line: 2, column: 3 } });
  assert.deepEqual(new SourceMapConsumer(map.toJSON()).originalPositionFor({ line: 1, column: 0 }), {
    source: 'input.css', line: 2, column: 3, name: null,
  });
  assert.throws(() => new SourceMapConsumer({ version: 3, sections: [
    { offset: { line: 1e9, column: 0 }, map: map.toJSON() },
  ] }), /Section offset line/);
});
