const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const vm = require('node:vm');
const ts = require('typescript');

test('sign-out redirects without unmounting the navigator, then reveals the login route', () => {
  let path = '/', effect;
  const calls = [];
  const owner = { configured: true, session: { tokenId: 'test' } };
  const navigator = { id: 'persistent-stack' };
  const context = { exports: {}, require: name => ({
    'react': { useEffect: fn => { effect = fn; } },
    'react/jsx-runtime': { jsx: (type, props) => ({ type, props }) },
    'react-native': { View: 'View' },
    'expo-router': { usePathname: () => path, useRouter: () => ({ replace: value => { calls.push(value); path = value; } }) },
    '@/data/controller-profiles': { useControllerProfiles: () => ({ selectedId: 'hub', ready: true }) },
    '@/data/configuration-context': { useDeviceConfiguration: () => ({ config: { devices: [] } }) },
    '@/data/owner-context': { useOwnerAccount: () => owner },
  })[name] };
  vm.runInNewContext(ts.transpileModule(fs.readFileSync('src/components/devices/profile-gate.tsx', 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX } }).outputText, context);
  const render = () => context.exports.ProfileGate({ children: navigator });
  assert.equal(render().props.children, navigator);
  owner.session = null;
  const redirecting = render();
  assert.equal(redirecting.props.children, navigator);
  assert.equal(redirecting.props.pointerEvents, 'none');
  effect();
  assert.deepEqual(calls, ['/account']);
  const login = render();
  assert.equal(login.props.children, navigator);
  assert.equal(login.props.pointerEvents, 'auto');
  effect();
  assert.deepEqual(calls, ['/account']);
});
