const assert = require('node:assert/strict');
const fs = require('node:fs');
const test = require('node:test');
const vm = require('node:vm');
const ts = require('typescript');

function client(result) {
  const writes = [];
  const module = { exports: {} };
  vm.runInNewContext(ts.transpileModule(fs.readFileSync('src/data/controller-api.ts', 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS },
  }).outputText, {
    exports: module.exports, require: name => name === './credential-store'
      ? { writePairing: async (...args) => writes.push(args) }
      : { normalizeBaseUrl: value => new URL(value).origin },
    AbortController, setTimeout, clearTimeout,
    fetch: async () => ({ ok: true, json: async () => result }),
  });
  return { pair: module.exports.pairController, writes };
}

const valid = { controllerId: 'controller-test', tokenId: 'pair-test', token: 'a'.repeat(43) };

test('pairing persists only validated fields and preserves the selected controller address', async () => {
  const api = client({ ...valid, baseUrl: 'http://unselected.invalid', extra: 'ignored' });
  const result = await api.pair('local-device', 'https://controller.test', '00000000');
  assert.equal(result.baseUrl, 'https://controller.test');
  assert.deepEqual(Object.keys(result).sort(), ['baseUrl', 'controllerId', 'token', 'tokenId']);
  assert.equal(api.writes.length, 1);
  assert.equal(api.writes[0][0], 'local-device');
});

test('malformed controller credentials are never saved', async () => {
  for (const result of [null, {}, { ...valid, token: '' }, { ...valid, token: 'a'.repeat(257) },
    { ...valid, tokenId: '../bad' }, { ...valid, controllerId: 7 }, { ...valid, token: 'a'.repeat(32) + '\r\n' }]) {
    const api = client(result);
    await assert.rejects(api.pair('local-device', 'https://controller.test', '00000000'), /invalid pairing response/);
    assert.equal(api.writes.length, 0);
  }
});
