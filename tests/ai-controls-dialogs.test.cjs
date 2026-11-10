const test = require('node:test'); const assert = require('node:assert/strict'); const fs = require('node:fs'); const vm = require('node:vm'); const ts = require('typescript');
const transpile = path => ts.transpileModule(fs.readFileSync(path, 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX } }).outputText;
const data = { exports: {}, Set }; vm.runInNewContext(transpile('src/data/ai-control.ts'), data);
function render(file, exported, props, overrides = {}) {
  let active = { name: '', index: 0 }; const text = [], elements = [];
  const node = (type, props) => ({ type, props: props || {} });
  const scope = { exports: {}, Date, Intl, crypto: { randomUUID: () => 'fixture-intent' }, require(name) {
    if (name === 'react/jsx-runtime') return { jsx: node, jsxs: node, Fragment: 'Fragment' };
    if (name === 'react') return { useRef: value => ({ current: value }), useState(initial) { const index = active.index++, key = `${active.name}:${index}`; return [key in overrides ? overrides[key] : typeof initial === 'function' ? initial() : initial, () => {}]; } };
    if (name === 'react-native') return { View: 'View', Platform: { OS: 'web' } };
    if (name.endsWith('/settings-ui')) return { Action: 'Action', Copy: 'Copy', Field: 'Field', Heading: 'Heading' };
    if (name.endsWith('/confirmation-dialog')) return { ConfirmationDialog: props => props.visible ? node('Modal', { children: [props.children, props.footer] }) : null };
    if (name.endsWith('/binary-switch')) return { BinarySwitch: 'Switch' };
    if (name.endsWith('/ai-control')) return data.exports;
    if (name.endsWith('/prompt-reminders')) return { reviewTime: value => new Date(value).getTime() };
    if (name.endsWith('/tokens')) return { tokens: { space: {} } };
    if (name === './ai-controls-ui') return { AiRow: 'Row' };
    if (name === './ai-help') return { AiHelp: () => null };
    throw Error(name);
  } };
  vm.runInNewContext(transpile(file), scope);
  function visit(value) {
    if (value == null || typeof value === 'boolean') return;
    if (Array.isArray(value)) return value.forEach(visit);
    if (typeof value !== 'object') { text.push(String(value)); return; }
    if (typeof value.type === 'function') { const previous = active; active = { name: value.type.name, index: 0 }; visit(value.type(value.props)); active = previous; return; }
    elements.push(value); if (value.props.label) text.push(value.props.label); visit(value.props.children);
  }
  visit(node(scope.exports[exported], props)); return { text: text.join(' '), elements };
}
const row = { id: 'hermes', installationId: 'installation', controllerId: 'controller', deviceId: 'a', tool: 'hermes', connection: 'available', capabilities: { messages: true }, consent: { revision: 1, messages: false } };
const control = () => ({ device: { id: 'a', name: 'Device A', revision: 1 }, workspaceRevision: 1, connections: { controllerId: 'controller', connections: [row] }, reviews: { records: [] }, busy: false, loading: false, notice: '', error: '', refresh() {} });
test('a same-ID foreign-device rebind cannot become the current permission draft', () => {
  const c = control(); c.connections.connections = [{ ...row, deviceId: 'b', consent: { ...row.consent, revision: 2 } }];
  const r = render('src/components/agents/connection-permissions.tsx', 'ConnectionPermissions', { connection: row, control: c, onClose() {} });
  assert.equal(r.elements.find(e => e.props.label === 'Review current permission').props.disabled, true);
  assert.equal(r.elements.find(e => e.props.label === 'Turn permission off').props.disabled, true);
});
test('permission and review editors expose refresh after save failure without discarding drafts', () => {
  for (const [file, exported, props, overrides, label] of [
    ['connection-permissions', 'ConnectionPermissions', { connection: row }, {}, 'Refresh connection data'],
    ['controller-reviews', 'ControllerReviews', {}, { 'ControllerReviews:0': 'open' }, 'Refresh review data'],
  ]) {
    const c = control(); c.error = 'Save unavailable. Draft kept.';
    const r = render(`src/components/agents/${file}.tsx`, exported, { ...props, control: c, onClose() {} }, overrides);
    assert.match(r.text, /Draft kept/); assert.equal(r.elements.find(e => e.props.label === label).props.disabled, false);
  }
});
test('409 conflict and capacity feedback remains visible inside each open modal', () => {
  const notice = 'Review storage is full, including closed items. No prompt was saved.';
  const c = control(); c.notice = notice;
  const editor = render('src/components/agents/controller-reviews.tsx', 'ControllerReviews', { control: c }, { 'ControllerReviews:0': 'open' });
  assert.ok(editor.text.includes(notice));
  const permission = render('src/components/agents/connection-permissions.tsx', 'ConnectionPermissions', { connection: row, control: c, onClose() {} });
  assert.ok(permission.text.includes(notice));
  c.reviews.records = [{ id: 'intent', deviceId: 'a', state: 'due', prompt: 'Fixture only', dueAt: 1800000000000 }];
  const selected = render('src/components/agents/controller-reviews.tsx', 'ControllerReviews', { control: c }, { 'ControllerReviews:1': 'intent' });
  assert.ok(selected.text.includes(notice));
});
