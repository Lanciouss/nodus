const test = require('node:test'), assert = require('node:assert/strict'), fs = require('node:fs'), vm = require('node:vm'), ts = require('typescript');
const compile = path => ts.transpileModule(fs.readFileSync(path, 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX } }).outputText;
const model = { exports: {} }; vm.runInNewContext(compile('src/domain/ai-preview.ts'), model);
function harness(file = 'conversation-preview', props = {}) {
  const states = new Map(), refs = new Map(), effects = new Map(), callbacks = new Map(), intervals = new Map(), frames = new Map(), listeners = new Map();
  let active, cursor, dirty, output, clock = 100000, routeActive = true, timerId = 0; const queued = [];
  const node = (type, props) => ({ type, props: props || {} });
  const key = () => `${active}:${cursor++}`;
  const same = (a, b) => a && b && a.length === b.length && a.every((v, i) => v === b[i]);
  const react = {
    useState(initial) { const k = key(); if (!states.has(k)) states.set(k, typeof initial === 'function' ? initial() : initial); return [states.get(k), update => { const next = typeof update === 'function' ? update(states.get(k)) : update; if (next !== states.get(k)) { states.set(k, next); dirty = true; } }]; },
    useRef(initial) { const k = key(); if (!refs.has(k)) refs.set(k, { current: initial }); return refs.get(k); },
    useCallback(fn, deps) { const k = key(), old = callbacks.get(k); if (!old || !same(old.deps, deps)) callbacks.set(k, { deps, fn }); return callbacks.get(k).fn; },
    useEffect(fn, deps) { const k = key(), old = effects.get(k); if (!old || !same(old.deps, deps)) { effects.set(k, { deps, cleanup: old?.cleanup }); queued.push(() => { effects.get(k).cleanup?.(); effects.get(k).cleanup = fn(); }); } },
  };
  const ctx = { exports: {}, Date: class extends Date { static now() { return clock; } }, document: { visibilityState: 'visible', addEventListener: (name, fn) => listeners.set(name, fn), removeEventListener: name => listeners.delete(name) },
    setInterval: fn => { const id = ++timerId; intervals.set(id, fn); return id; }, clearInterval: id => intervals.delete(id),
    requestAnimationFrame: fn => { const id = ++timerId; frames.set(id, fn); return id; }, cancelAnimationFrame: id => frames.delete(id), require(name) {
      if (name === 'react') return react;
      if (name === 'react/jsx-runtime') return { jsx: node, jsxs: node, Fragment: 'Fragment' };
      if (name === 'expo-router') return { useFocusEffect: fn => react.useEffect(() => routeActive ? fn() : undefined, [routeActive, fn]) };
      if (name === 'react-native') return { View: 'View', Pressable: 'Pressable', ScrollView: 'ScrollView', TextInput: 'TextInput', StyleSheet: { create: v => v }, Platform: { OS: 'web' }, useWindowDimensions: () => ({ width: 375, height: 812 }), AppState: { currentState: 'active', addEventListener: () => ({ remove() {} }) } };
      if (name === 'expo-image') return { Image: 'Image' };
      if (name === 'react-native-svg') return { __esModule: true, default: 'Svg', Path: 'Path' };
      if (name.endsWith('/text')) return { Text: 'Text' };
      if (name.endsWith('/settings-ui')) return { Action: 'Action', Copy: 'Copy', BackLink: 'Back', Choices: 'Choices' };
      if (name.endsWith('/confirmation-dialog')) return { ConfirmationDialog: p => p.visible ? node('Dialog', p) : null };
      if (name.endsWith('/ui-icon')) return { UiIcon: 'Icon' };
      if (name.endsWith('/icon-button')) return { IconButton: 'IconButton' };
      if (name.endsWith('/use-reduced-motion')) return { useReducedMotionPreference: () => false };
      if (name.endsWith('/content-entry')) return { useContentEntry: () => null };
      if (name.endsWith('/focus-visible')) return { keyboardFocusVisible: () => false };
      if (name.endsWith('/theme-context')) return { usePowerTheme: () => ({ theme: {} }) };
      if (name.endsWith('/tokens')) return { tokens: { space: {}, radius: {}, type: { mono: {}, caption: {}, callout: {}, body: {} } } };
      if (name.endsWith('/ai-preview')) return model.exports;
      if (name === './ai-controls-ui') return { AiRow: 'Row', ToolLogo: 'Logo' };
      if (name.includes('assets/')) return name;
      throw Error(`Unexpected dependency ${name}`);
    } };
  vm.runInNewContext(compile(`src/components/agents/${file}.tsx`), ctx);
  const Component = ctx.exports[file === 'conversation-preview' ? 'ConversationPreview' : 'AiAddMenu'];
  const all = [], texts = [];
  function visit(value) {
    if (value == null || typeof value === 'boolean') return;
    if (Array.isArray(value)) return value.forEach(visit);
    if (typeof value !== 'object') { texts.push(String(value)); return; }
    if (typeof value.type === 'function') { const old = [active, cursor]; active = value.type.name + (value.props.message?.id ?? ''); cursor = 0; visit(value.type(value.props)); [active, cursor] = old; return; }
    all.push(value); visit(value.props.children); if (value.props.footer) visit(value.props.footer);
  }
  function render() { let count = 0; do { assert.ok(count++ < 25, 'render loop'); dirty = false; active = 'Root'; cursor = 0; output = Component({ tool: 'Claude', deviceName: 'Fixture laptop', onBack() {}, ...props }); for (const fn of queued.splice(0)) fn(); } while (dirty); all.length = texts.length = 0; visit(output); }
  render();
  return { ctx, intervals, frames, render, get text() { return texts.join(' '); }, get nodes() { return all; },
    find(label) { const element = all.find(e => e.props.accessibilityLabel === label || e.props.label === label || e.props.title === label); assert.ok(element, label); return element; },
    click(label) { const element = all.find(e => typeof e.props.onPress === 'function' && (e.props.accessibilityLabel === label || e.props.label === label || e.props.title === label)); assert.ok(element, label); element.props.onPress(); render(); },
    advance(ms) { clock += ms; for (const fn of [...intervals.values()]) fn(); render(); },
    blur() { routeActive = false; render(); }, show() { ctx.document.visibilityState = 'visible'; listeners.get('visibilitychange')?.(); render(); }, hide() { ctx.document.visibilityState = 'hidden'; listeners.get('visibilitychange')?.(); render(); },
    flushFrames() { for (const [id, fn] of [...frames]) { frames.delete(id); fn(); } render(); },
    dispose() { for (const e of effects.values()) e.cleanup?.(); },
  };
}
test('preview phases and clock are deterministic and never expose a provider operation', () => {
  assert.equal(model.exports.elapsedLabel(65), '1:05'); assert.equal(model.exports.elapsedLabel(NaN), '0:00');
  assert.equal(model.exports.previewPhase(3), 0); assert.equal(model.exports.previewPhase(4), 1); assert.equal(model.exports.previewPhase(9), 2); assert.equal(model.exports.previewPhase(14), 3);
  assert.equal(model.exports.previewReply(8).role, 'assistant'); assert.equal(model.exports.initialPreviewMessages[0].image, 'screen');
});
test('visible preview timer advances, completes once and cleans up on route exit', () => {
  const h = harness(); assert.match(h.text, /0:03/); assert.equal(h.intervals.size, 1);
  h.advance(4000); assert.match(h.text, /0:07/); assert.match(h.text, /Reviewing the layout/);
  h.advance(7000); assert.equal(h.intervals.size, 0); assert.match(h.text, /quiet progress timer/);
  const before = h.text; h.advance(20000); assert.equal(h.text, before);
  h.click('Replay conversation preview'); assert.equal(h.intervals.size, 1); h.blur(); assert.equal(h.intervals.size, 0); h.dispose();
});
test('hidden preview pauses ticking and catches up from elapsed time when shown', () => {
  const h = harness(); h.hide(); assert.equal(h.intervals.size, 0); h.advance(4000); assert.match(h.text, /0:03/);
  h.show(); assert.match(h.text, /0:07/); assert.equal(h.intervals.size, 1); h.dispose(); assert.equal(h.intervals.size, 0);
});
test('sample images open, attach and send locally; Stop prevents a later reply', () => {
  const h = harness(); h.click('Stop preview response'); assert.match(h.text, /Stopped/); h.advance(30000); assert.doesNotMatch(h.text, /quiet progress timer/);
  h.click('Open Device screenshot'); assert.ok(h.nodes.some(n => n.type === 'Dialog' && n.props.title === 'Device screenshot'));
  h.nodes.find(n => n.type === 'Dialog' && n.props.title === 'Device screenshot').props.onClose(); h.render();
  h.click('Attach sample image'); h.click('Device screenshot');
  assert.ok(h.find('Remove sample attachment')); h.find('Preview message').props.onChangeText('Check this image'); h.render(); h.click('Send preview message');
  assert.match(h.text, /Check this image/); assert.equal(h.intervals.size, 1); h.advance(14000); assert.match(h.text, /quiet progress timer/); h.dispose();
});
test('provider selection is explicit, auto mode refreshes inventory without claiming discovery', () => {
  let refreshed = 0, selected = null; const rows = [{ id: 'one', deviceId: 'a' }, { id: 'two', deviceId: 'a' }, { id: 'foreign', deviceId: 'b' }];
  const h = harness('ai-add-menu', { control: { device: { id: 'a', name: 'A' }, connections: { connections: rows }, refresh() { refreshed++; } }, onConnection: row => { selected = row.id; } });
  h.click('Add conversation or provider'); h.click('Provider or CLI');
  assert.ok(h.find('Hermes · one')); assert.ok(h.find('Hermes · two')); assert.ok(!h.nodes.some(n => n.props.title?.includes('foreign')));
  h.find('Find tools').props.onChange('auto'); h.render(); assert.match(h.text, /Auto-detection isn’t available/); h.click('Refresh registered tools'); assert.equal(refreshed, 1);
  h.find('Find tools').props.onChange('manual'); h.render(); const dialog = h.nodes.find(n => n.type === 'Dialog'); h.click('Hermes · two'); assert.equal(selected, null); dialog.props.onClosed(); h.flushFrames(); assert.equal(selected, 'two'); h.dispose();
});
test('deferred menu actions are canceled when device/owner view unmounts', () => {
  let opened = 0; const h = harness('ai-add-menu', { control: { device: { id: 'a' }, connections: { connections: [] } }, onPreview() { opened++; } });
  h.click('Add conversation or provider'); h.click('Conversation'); const dialog = h.nodes.find(n => n.type === 'Dialog'); h.click('Open conversation preview'); dialog.props.onClosed(); assert.equal(h.frames.size, 1); h.dispose(); h.flushFrames(); assert.equal(opened, 0);
});
