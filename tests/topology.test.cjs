const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const vm = require('node:vm');
const ts = require('typescript');
function load(path, dependencies = {}) {
  const scope = { exports: {}, require: name => dependencies[name] };
  vm.runInNewContext(ts.transpileModule(fs.readFileSync(path, 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText, scope);
  return scope.exports;
}
const { deviceTopology } = load('src/domain/topology.ts');
const hub = { id: 'hub', controller: {}, controllerId: 'hub' };
const children = Array.from({ length: 9 }, (_, index) => ({ id: `child-${index}`, controller: null, controllerId: 'hub' }));

test('topology preserves identities, relationships and input across phone and desktop widths', () => {
  const devices = [hub, ...children, { id: 'other-hub', controller: {}, controllerId: 'other-hub' }, { id: 'unassigned', controller: null, controllerId: null }];
  const original = JSON.stringify(devices);
  for (const width of [280, 320, 375, 760]) {
    const result = deviceTopology(devices, width);
    assert.equal(result.nodes.length, devices.length);
    assert.equal(new Set(result.nodes.map(node => node.device.id)).size, devices.length);
    for (const node of result.nodes) {
      assert.ok(node.x >= 61 && node.x + 61 <= width);
      assert.ok(node.y + 90 <= result.height);
      if (node.device.id.startsWith('child-')) assert.equal(node.parentId, 'hub');
      if (node.parentId) assert.ok(result.nodes.find(parent => parent.device.id === node.parentId).y < node.y);
    }
    assert.equal(JSON.stringify(devices), original);
  }
});

test('empty topology creates no placeholder devices or connections', () => {
  assert.equal(deviceTopology([], 320).nodes.length, 0);
});

test('expanded maps retain every device and leave space between multiple child rows', () => {
  const tokens = load('src/theme/tokens.ts', { './typography': load('src/theme/typography.ts') });
  const { mapLayout } = load('src/components/premium/map-layout.ts', {
    '@/domain/topology': { deviceTopology }, '@/theme/tokens': tokens,
  });
  const devices = [hub, ...children.slice(0, 4)];
  const original = JSON.stringify(devices);
  for (const width of [280, 335, 680]) {
    const result = mapLayout(devices, width, 900);
    assert.equal(result.nodes.length, devices.length);
    for (const node of result.nodes) assert.ok(node.y + 100 <= result.height);
    const rows = [...new Set(result.nodes.filter(node => node.parentId).map(node => node.y))].sort((a, b) => a - b);
    for (let i = 1; i < rows.length; i++) assert.ok(rows[i] - rows[i - 1] >= 150);
  }
  assert.equal(JSON.stringify(devices), original);
});

test('live compact maps cap the phone-to-hub gap and preserve every branch on short and tall screens', () => {
  const tokens = load('src/theme/tokens.ts', { './typography': load('src/theme/typography.ts') });
  const { mapLayout } = load('src/components/premium/map-layout.ts', {
    '@/domain/topology': { deviceTopology }, '@/theme/tokens': tokens,
  });
  const longHub = { ...hub, name: 'A long controller name that wraps onto two lines' };
  for (const devices of [[longHub], [longHub, children[0]], [longHub, ...children]]) {
    for (const width of [280, 375, 760]) for (const available of [240, 340, 500, 700]) {
      const result = mapLayout(devices, width, available, true);
      const controller = result.nodes.find(node => node.device.controller);
      assert.ok(controller.y - 24 >= 112 && controller.y - 24 <= 136);
      assert.equal(result.nodes.length, devices.length);
      assert.ok(result.height >= available);
      for (const node of result.nodes) {
        assert.ok(node.y + 102 <= result.height, 'node and two-line label remain reachable');
        if (node.parentId) assert.ok(node.y - controller.y >= 160);
      }
      const rows = [...new Set(result.nodes.map(node => node.y))].sort((a, b) => a - b);
      for (let i = 1; i < rows.length; i++) assert.ok(rows[i] - rows[i - 1] >= 160);
    }
  }
  assert.equal(mapLayout([], 375, 340, true).nodes.length, 0);
});

test('every theme keeps body, error and primary-action text above 4.5:1 contrast', () => {
  const tokens = load('src/theme/tokens.ts', { './typography': load('src/theme/typography.ts') });
  const palette = load('src/theme/reference-palette.ts', { './tokens': tokens, '@/theme/tokens': tokens });
  const { themes } = load('src/theme/themes.ts', { './reference-palette': palette, '@/theme/tokens': tokens });
  function luminance(hex) {
    const components = hex.slice(1, 7).match(/../g).map(channel => parseInt(channel, 16) / 255).map(channel => channel <= .04045 ? channel / 12.92 : ((channel + .055) / 1.055) ** 2.4);
    return components[0] * .2126 + components[1] * .7152 + components[2] * .0722;
  }
  for (const theme of Object.values(themes)) {
    for (const background of [theme.background, theme.surface, theme.surfaceHigh]) {
      for (const foreground of [theme.text, theme.textSecondary, theme.danger]) {
        const a = luminance(foreground), b = luminance(background);
        assert.ok((Math.max(a, b) + .05) / (Math.min(a, b) + .05) >= 4.5, `${theme.name}: ${foreground} on ${background}`);
      }
    }
    const a = luminance(theme.accent), b = luminance(theme.background);
    assert.ok((a + .05) / (b + .05) >= 4.5, theme.name);
  }
});
