const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const vm = require('node:vm');
const ts = require('typescript');

const navigation = [];
const context = { exports: {}, require: name => {
  if (name.endsWith('/use-motion-router')) return { useRouter: () => ({ push: destination => navigation.push(destination) }) };
  if (name.endsWith('/time')) return { displayClock: value => value === '08:50' ? '8:50 AM' : value, displayOccurrence: value => value ? 'Tomorrow · 8:50 AM' : 'None scheduled' };
  if (name === 'react/jsx-runtime') return { jsx: (type, props) => ({ type, props }) };
  return {};
} };
vm.runInNewContext(ts.transpileModule(fs.readFileSync('src/components/devices/schedule-summary.tsx', 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX } }).outputText, context);
const { scheduleDescription, ScheduleSummary } = context.exports;
const saved = { rule: { enabled: false, time: '08:50' }, next: null };

test('disabled, exhausted and unavailable schedules remain distinct', () => {
  assert.equal(scheduleDescription(saved).value, 'Off');
  assert.equal(scheduleDescription(saved).detail, 'Saved time: 8:50 AM');
  assert.equal(scheduleDescription({ ...saved, rule: { ...saved.rule, enabled: true } }).detail, 'No upcoming event');
  assert.equal(scheduleDescription(null).value, 'Unavailable');
});

test('last-known schedules show their uncertainty and route to device recovery', () => {
  const schedule = { ...saved, rule: { ...saved.rule, enabled: true }, next: 'future' };
  assert.match(scheduleDescription(schedule, true).detail, /Last-known.*Refresh/);
  assert.doesNotMatch(scheduleDescription(schedule, true).detail, /Tomorrow/);
  navigation.length = 0;
  ScheduleSummary({ id: 'selected-device', kind: 'boot', schedule, stale: true }).props.onPress();
  assert.equal(navigation[0].pathname, '/devices/detail');
  assert.equal(navigation[0].params.id, 'selected-device');
});

test('fresh schedule navigation retains the correct device and action', () => {
  navigation.length = 0;
  ScheduleSummary({ id: 'other-device', kind: 'shutdown', schedule: saved }).props.onPress();
  assert.equal(navigation[0].pathname, '/schedules/edit');
  assert.equal(navigation[0].params.id, 'other-device');
  assert.equal(navigation[0].params.kind, 'shutdown');
});
