const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const vm = require('node:vm');
const ts = require('typescript');

function harness() {
  const slots = [], pending = [], sockets = [], terms = [];
  let cursor = 0;
  const host = { clientWidth: 640, clientHeight: 480 };
  const theme = { background: '#020507', text: '#F2F5F7', accent: '#39E8F5' };
  const react = {
    useRef(value) { const i = cursor++; return slots[i] ??= { current: value }; },
    useState(initial) { const i = cursor++; slots[i] ??= { value: typeof initial === 'function' ? initial() : initial }; return [slots[i].value, value => { slots[i].value = value; }]; },
    useEffect(effect, deps) {
      const i = cursor++, previous = slots[i];
      if (!previous || deps.some((value, index) => !Object.is(value, previous.deps[index]))) pending.push(() => { previous?.cleanup?.(); slots[i] = { deps, cleanup: effect() }; });
    },
  };
  class Terminal {
    constructor(options) { this.options = options; this.cols = 80; this.rows = 24; this.focusCount = 0; this.disposeCount = 0; terms.push(this); }
    loadAddon() {} open() {} write() {} focus() { this.focusCount++; }
    onData(callback) { this.input = callback; return { dispose() {} }; }
    dispose() { this.disposeCount++; }
  }
  class Socket {
    static OPEN = 1;
    constructor(url) { this.url = url; this.readyState = 1; this.closeCount = 0; this.sent = []; sockets.push(this); }
    send(value) { this.sent.push(JSON.parse(value)); }
    close() { this.closeCount++; }
  }
  const jsx = (type, props) => { if (type === 'div' && props.ref) props.ref.current = host; return { type, props }; };
  const context = { exports: {}, URL, WebSocket: Socket, ResizeObserver: class { observe() {} disconnect() {} }, require(name) {
    if (name === 'react') return react;
    if (name === 'react/jsx-runtime') return { jsx, jsxs: jsx };
    if (name === 'react-native') return { View: 'View' };
    if (name === '@/theme/theme-context') return { usePowerTheme: () => ({ theme }) };
    if (name === '@/theme/tokens') return { tokens: { type: { mono: { fontFamily: 'monospace', fontSize: 13, lineHeight: 20 } }, space: { lg: 16, md: 12, sm: 8 } } };
    if (name === '@xterm/xterm') return { Terminal };
    if (name === '@xterm/addon-fit') return { FitAddon: class { fit() {} } };
    return {};
  } };
  vm.runInNewContext(ts.transpileModule(fs.readFileSync('src/components/terminal/terminal-view.web.tsx', 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX } }).outputText, context);
  const pairing = { baseUrl: 'https://controller.example', token: 'test-only' }, onClosed = () => {};
  const render = props => { cursor = 0; context.exports.default({ pairing, target: 'server', onClosed, active: true, ...props }); while (pending.length) pending.shift()(); };
  const unmount = () => { slots.forEach(slot => slot?.cleanup?.()); };
  return { render, unmount, sockets, terms };
}
const tick = () => new Promise(resolve => setImmediate(resolve));

test('switching a terminal tab preserves the authenticated socket and disables hidden input', async () => {
  const h = harness(); h.render(); await tick();
  assert.equal(h.sockets.length, 1);
  const socket = h.sockets[0], term = h.terms[0];
  socket.onopen(); socket.onmessage({ data: JSON.stringify({ type: 'started' }) });
  h.render({ active: false });
  assert.equal(socket.closeCount, 0);
  assert.equal(term.options.disableStdin, true);
  h.render({ active: true });
  assert.equal(h.sockets.length, 1);
  assert.equal(term.options.disableStdin, false);
  assert.ok(term.focusCount >= 2);
  assert.equal(socket.sent.filter(message => message.token).length, 1);
  h.unmount();
  assert.equal(socket.closeCount, 1);
  assert.equal(term.disposeCount, 1);
});
test('closing a tab before the terminal loads never opens a socket', async () => {
  const h = harness(); h.render(); h.unmount(); await tick();
  assert.equal(h.sockets.length, 0);
});
test('changing the target disposes the old shell before opening another', async () => {
  const h = harness(); h.render(); await tick();
  h.render({ target: 'laptop' }); await tick();
  assert.equal(h.sockets.length, 2);
  assert.equal(h.sockets[0].closeCount, 1);
  assert.equal(h.terms[0].disposeCount, 1);
  assert.match(String(h.sockets[1].url), /laptop\/socket$/);
  h.unmount();
});
