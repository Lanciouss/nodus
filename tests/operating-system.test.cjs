const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const vm = require('node:vm');
const ts = require('typescript');
const scope = { exports: {} };
vm.runInNewContext(ts.transpileModule(fs.readFileSync('src/domain/operating-system.ts', 'utf8'), {
  compilerOptions: { module: ts.ModuleKind.CommonJS },
}).outputText, scope);
const { osLogoId, clientOperatingSystem } = scope.exports;

test('OS logos prefer the reported distro, then its family, without guessing unknown devices', () => {
  assert.equal(osLogoId('Ubuntu', ['debian']), 'ubuntu');
  assert.equal(osLogoId('endeavouros', ['arch']), 'arch');
  assert.equal(osLogoId('Arch Linux'), 'arch');
  assert.equal(osLogoId('iOS'), 'apple');
  assert.equal(osLogoId('Windows'), 'windows11');
  assert.equal(osLogoId('unreported'), undefined);
  assert.equal(osLogoId(), undefined);
});

test('the app identifies iPhones, desktop-mode iPads, Android, and desktop clients', () => {
  assert.equal(clientOperatingSystem('iPhone OS 27'), 'ios');
  assert.equal(clientOperatingSystem('Macintosh', 'MacIntel', 5), 'ios');
  assert.equal(clientOperatingSystem('Macintosh', 'MacIntel', 0), 'macos');
  assert.equal(clientOperatingSystem('Linux; Android 17'), 'android');
  assert.equal(clientOperatingSystem('Windows NT 10.0'), 'windows');
  assert.equal(clientOperatingSystem('X11; Linux x86_64'), 'linux');
  assert.equal(clientOperatingSystem('Unknown client'), undefined);
});
