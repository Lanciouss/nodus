const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const ts = require('typescript');
function client(fetch = async () => { throw Error('Unexpected network'); }, origin = 'https://controller.example') {
  const scope = { exports: {}, location: { origin }, fetch, TextDecoder, Set, URL, Date, AbortController };
  vm.runInNewContext(ts.transpileModule(fs.readFileSync('src/data/ai-control.ts', 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText, scope);
  return scope.exports;
}
const controllerId = 'controller-1', owner = { controllerId, baseUrl: 'https://controller.example', token: 'synthetic-only' };
const row = () => ({ id: 'hermes-1', installationId: 'installation-1', controllerId, deviceId: 'laptop', tool: 'hermes', connection: 'available',
  capabilities: { messages: true, images: false, reply: false, approve: false }, consent: { revision: 3, messages: false, images: false, scope: 'future-only' }, captureActive: false });
const intent = () => ({ id: 'intent-1', deviceId: 'laptop', deviceRevision: 4, workspaceRevision: 7, dueAt: 1800000000000, prompt: 'Review only' });
test('connections bind controller and installation, refuse invented live capabilities and strip private extras', () => {
  const c = client(), envelope = connections => ({ schemaVersion: 1, controllerId, enabled: true, connections });
  const result = c.parseConnections(envelope([{ ...row(), rawTranscript: 'never copy' }]), controllerId);
  assert.equal(result.connections[0].rawTranscript, undefined);
  for (const change of [{ controllerId: 'wrong' }, { captureActive: true }, { tool: 'claude' }, { id: '../wrong' }, { capabilities: { ...row().capabilities, reply: true } }, { consent: { ...row().consent, revision: -1 } }]) {
    assert.throws(() => c.parseConnections(envelope([{ ...row(), ...change }]), controllerId));
  }
  assert.throws(() => c.parseConnections(envelope([row(), row()]), controllerId));
  assert.throws(() => c.parseConnections({ ...envelope([row()]), enabled: false }, controllerId));
  assert.throws(() => c.parseConnections(envelope(Array.from({ length: 17 }, (_, n) => ({ ...row(), id: `c-${n}` }))), controllerId));
});
test('invalidated reviews cannot retain stale prompts and queues remain bounded', () => {
  const c = client(), envelope = records => ({ schemaVersion: 1, controllerId, records });
  const invalid = { ...intent(), state: 'invalidated' }; delete invalid.prompt;
  assert.equal(c.parseReviews(envelope([invalid]), controllerId).records[0].prompt, undefined);
  assert.throws(() => c.parseReviews(envelope([{ ...invalid, prompt: 'stale' }]), controllerId));
  assert.throws(() => c.parseReviews(envelope([{ ...intent(), workspaceRevision: 0, state: 'due' }]), controllerId));
  assert.throws(() => c.parseReviews(envelope([{ ...invalid, state: 'due' }]), controllerId));
  assert.throws(() => c.parseReviews(envelope([invalid, invalid]), controllerId));
  assert.throws(() => c.parseReviews(envelope(Array.from({ length: 129 }, (_, n) => ({ ...invalid, id: `r-${n}` }))), controllerId));
  assert.throws(() => c.parseReviews(envelope([]), 'foreign-controller'));
});
test('review drafts keep original binding; Unicode counts code points and past reviews are allowed', () => {
  const c = client(), draft = intent(), device = { id: 'laptop', revision: 4 };
  assert.equal(c.reviewDraftError({ ...draft, prompt: '😀'.repeat(4000) }, device, 7, draft.dueAt), '');
  assert.match(c.reviewDraftError({ ...draft, prompt: '😀'.repeat(4001) }, device, 7, draft.dueAt), /4,000/);
  assert.match(c.reviewDraftError(draft, device, 8, draft.dueAt), /Workspace changed/);
  assert.match(c.reviewDraftError(draft, { ...device, revision: 5 }, 7, draft.dueAt), /Workspace changed/);
  assert.match(c.reviewDraftError(draft, { ...device, id: 'other' }, 7, draft.dueAt), /Workspace changed/);
  assert.equal(c.reviewDraftError(draft, device, 7, draft.dueAt + 1000), '');
  assert.match(c.reviewDraftError({ ...draft, dueAt: draft.dueAt + 91 * 86400000 }, device, 7, draft.dueAt), /90 days/);
});
test('managed devices use their controller connection without mixing profile and API identities', () => {
  const c = client(), device = { id: 'laptop', controllerId: 'local-hub' };
  const config = { connections: [{ controllerId: 'local-hub', baseUrl: owner.baseUrl }] };
  assert.equal(c.aiDeviceEligible(owner, config, device), true);
  assert.equal(c.aiDeviceEligible(owner, config, { ...device, controllerId: 'foreign' }), false);
  assert.equal(c.aiDeviceEligible(null, config, device), false);
  const inventory = { controllerId, connections: [row()] };
  assert.equal(c.selectedConnection(inventory, 'laptop', 'hermes-1').id, 'hermes-1');
  const rebound = { controllerId, connections: [{ ...row(), deviceId: 'other', consent: { ...row().consent, revision: 4 } }] };
  assert.equal(c.selectedConnection(rebound, 'laptop', 'hermes-1'), undefined);
});
test('transport sends exact authenticated no-store JSON paths and rejects cross-origin or query aliases', async () => {
  const calls = [], c = client(async (url, options) => { calls.push({ url, options }); return new Response(JSON.stringify({ ok: true })); });
  const signal = new AbortController().signal, body = intent();
  await c.requestAi(owner, '/v1/ai-review-queue', signal, v => v, body);
  assert.equal(calls[0].url, owner.baseUrl + '/v1/ai-review-queue');
  assert.equal(calls[0].options.body, JSON.stringify(body)); assert.equal(calls[0].options.redirect, 'error');
  assert.equal(calls[0].options.headers.Authorization, 'Bearer synthetic-only');
  assert.equal(calls[0].options.signal, signal); assert.equal(calls[0].options.cache, 'no-store');
  await assert.rejects(c.requestAi({ ...owner, baseUrl: 'https://foreign.example' }, '/v1/ai-review-queue', signal, v => v));
  await assert.rejects(c.requestAi(owner, '/v1/ai-review-queue?prompt=secret', signal, v => v));
  assert.equal(calls.length, 1);
});
test('conflicts, busy, auth and persistence failures keep status without echoing server private text', async () => {
  for (const [status, code] of [[409, 'consent_conflict'], [409, 'review_limit'], [401, 'unauthorized'], [403, 'owner_required'], [429, 'busy'], [503, 'review_unavailable']]) {
    const c = client(async () => new Response(JSON.stringify({ error: { code, message: 'private server detail' } }), { status }));
    await assert.rejects(c.requestAi(owner, '/v1/ai-review-queue', new AbortController().signal, v => v), error => {
      assert.equal(error.status, status); assert.equal(error.code, status === 401 || status === 403 ? 'owner_required' : code); assert.doesNotMatch(error.message, /private server detail/); return true;
    });
  }
});
test('empty and oversized non-JSON auth failures are still owner denials', async () => {
  for (const status of [401, 403]) for (const body of [null, '<html>' + 'x'.repeat(20000)]) {
    const c = client(async () => new Response(body, { status }));
    await assert.rejects(c.requestAi(owner, '/v1/ai-review-queue', new AbortController().signal, v => v), e => e.status === status);
  }
});
test('response bounds allow maximum Unicode queues, reject oversized metadata and malformed bodies', async () => {
  const maximum = Array.from({ length: 128 }, (_, n) => ({ ...intent(), id: `r-${n}`, prompt: '😀'.repeat(4000), state: 'scheduled' }));
  const escaped = JSON.stringify({ schemaVersion: 1, controllerId, records: maximum }).replace(/[\u007f-\uffff]/g, ch => '\\u' + ch.charCodeAt(0).toString(16).padStart(4, '0'));
  assert.ok(escaped.length > 6100000);
  const c = client(async () => new Response(escaped));
  assert.equal((await c.requestAi(owner, '/v1/ai-review-queue', new AbortController().signal, v => c.parseReviews(v, controllerId))).records.length, 128);
  for (const value of ['x'.repeat(65537), 'not-json']) {
    const bad = client(async () => new Response(value));
    await assert.rejects(bad.requestAi(owner, '/v1/ai-connections', new AbortController().signal, v => v));
  }
});
