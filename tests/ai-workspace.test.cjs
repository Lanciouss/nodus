const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const vm = require('node:vm');
const ts = require('typescript');

function render({ requested, tab = 'conversations', enabled = true, denied = false, signedIn = true } = {}) {
  const node = (type, props) => ({ type, props: props ?? {} });
  const devices = [{ id: 'hub', name: 'Selected controller', controller: {}, controllerId: 'hub' },
    { id: 'laptop', name: 'Selected laptop', controller: null, controllerId: 'hub' },
    { id: 'other', name: 'Other profile private machine', controller: {}, controllerId: 'other' }];
  const calls = [];
  const scope = { exports: {}, process: { env: {} }, require(name) {
    if (name === 'react/jsx-runtime') return { jsx: node, jsxs: node, Fragment: 'fragment' };
    if (name === 'react') return { useState: initial => [initial === 'conversations' ? tab : initial, () => {}] };
    if (name === 'react-native') return { View: 'View', Pressable: 'Pressable', ScrollView: 'ScrollView', Platform: { OS: 'web' }, StyleSheet: { create: value => value } };
    if (name === 'expo-router') return { useLocalSearchParams: () => ({ device: requested }) };
    if (name.endsWith('/text')) return { Text: 'Text' };
    if (name.endsWith('/primitives')) return { Surface: 'Surface' };
    if (name.endsWith('/settings-ui')) return { Action: 'Action', Choices: 'Choices', ConfigurationGate: 'Gate', Copy: 'Copy', Heading: 'Heading' };
    if (name.endsWith('/confirmation-dialog')) return { ConfirmationDialog: props => props.visible ? props.children : null };
    if (name.endsWith('/screen-shell')) return { ScreenShell: 'Shell' };
    if (name.endsWith('/ui-icon')) return { UiIcon: 'Icon' };
    if (name.endsWith('/focus-visible')) return { keyboardFocusVisible: () => false };
    if (name.endsWith('/content-entry')) return { useContentEntry: () => null };
    if (name.endsWith('/use-motion-router')) return { useRouter: () => ({ push() {}, setParams() {} }) };
    if (name.endsWith('/configuration-context')) return { useDeviceConfiguration: () => ({ config: { devices } }) };
    if (name.endsWith('/controller-profiles')) return { useControllerProfiles: () => ({ selectedId: 'hub' }), profileConfiguration: (config, selected) => ({ devices: config.devices.filter(d => d.id === selected || d.controllerId === selected) }) };
    if (name.endsWith('/agent-hub')) return { agentHubEnabled: enabled };
    if (name.endsWith('/use-agent-hub')) return { useAgentHub(id) {
      calls.push(id);
      return { controller: id === 'hub', signedIn, eligible: signedIn && id === 'hub', denied, loading: false, error: '', refresh() {}, overview: {
        connection: 'online', generation: 'fixture', observedAt: 1, sessions: [{ id: 'private-session', status: 'working', lifecycle: 'live', observedAt: 1 }],
      } };
    } };
    if (name.endsWith('/theme-context')) return { usePowerTheme: () => ({ theme: {} }) };
    if (name.endsWith('/tokens')) return { tokens: { space: {}, radius: {}, type: {} } };
    if (name === './agent-hub-panel') return { AgentHubPanel: () => null, observationAge: () => '0s ago' };
    if (name === './prompt-reminders') return { PromptReminders: 'Reminders' };
    throw new Error(`Unexpected module: ${name}`);
  } };
  vm.runInNewContext(ts.transpileModule(fs.readFileSync('src/components/agents/ai-workspace.tsx', 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX } }).outputText, scope);
  const text = [], elements = [];
  function visit(value) {
    if (value === null || value === undefined || typeof value === 'boolean') return;
    if (Array.isArray(value)) return value.forEach(visit);
    if (typeof value !== 'object') { text.push(String(value)); return; }
    if (typeof value.type === 'function') return visit(value.type(value.props));
    elements.push(value);
    if (value.props.label) text.push(value.props.label);
    visit(value.props.children);
  }
  visit(node(scope.exports.AiWorkspace));
  return { text: text.join(' '), calls, elements };
}

test('AI workspace scopes metadata to the selected device and refuses missing/foreign profile IDs', () => {
  assert.match(render().text, /Session 1/);
  const laptop = render({ requested: 'laptop' });
  assert.deepEqual(laptop.calls, ['laptop']);
  assert.match(laptop.text, /No AI connection for this device/);
  assert.doesNotMatch(laptop.text, /Session 1|Herdr session activity/);
  for (const requested of ['other', 'removed', ['hub', 'other']]) {
    const result = render({ requested });
    assert.deepEqual(result.calls, []);
    assert.doesNotMatch(result.text, /Other profile private machine|Session 1/);
    assert.match(result.text, /Choose an available device/);
  }
});

test('disabled feature renders no metadata hook or integration controls', () => {
  const result = render({ enabled: false });
  assert.deepEqual(result.calls, []);
  assert.match(result.text, /AI workspace is not enabled/);
  assert.doesNotMatch(result.text, /Session 1|Conversation history/);
});

test('missing or revoked owner access never renders retained metadata', () => {
  for (const access of [{ signedIn: false }, { denied: true }]) {
    const result = render(access);
    assert.match(result.text, /Sign in to view AI activity/);
    assert.doesNotMatch(result.text, /Session 1|Herdr session activity/);
  }
});

test('tool inventory is explicitly a connection list, not a detected or recorded chat inventory', () => {
  const result = render({ tab: 'tools' });
  for (const tool of ['Herdr', 'Hermes', 'Claude', 'Codex', 'Terminals']) assert.ok(result.text.includes(tool));
  assert.match(result.text, /Metadata only/);
  assert.match(result.text, /Connector not connected/);
  assert.match(result.text, /Recording requires separate permission for each tool on this device/);
  assert.doesNotMatch(result.text, /Recording enabled|Detected Claude|Captured conversation/);
});

test('blocked metadata cannot masquerade as an answerable question or an enabled approval policy', () => {
  const result = render({ tab: 'attention' });
  assert.match(result.text, /Questions aren’t connected yet/);
  assert.match(result.text, /Auto-confirm is off/);
  assert.match(result.text, /Commands, file changes and external actions always need your review/);
  assert.ok(!result.elements.some(e => ['TextInput', 'Input'].includes(e.type)));
});
