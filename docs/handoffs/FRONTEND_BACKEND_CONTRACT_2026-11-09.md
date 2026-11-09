# Frontend agent handoff — backend integration

**Ready for frontend handoff. Backend source accepted, published and remotely verified. Not deployed.**

All consent, queue, parser-privacy and rollback findings passed independent
re-review. Parent verification passes 234 backend tests, 48 installer/package
tests and 19 extracted-package HTTP checks. This is source acceptance, not
deployment approval or live conversation support. The queue's required
caller-observed `workspaceRevision` is specified below.

This is the integration entry point for the separate frontend agent. The backend
coordinator can stop; the frontend can implement the supported flows below.
Do not deploy or enable unsupported actions when consuming this contract.

Branch: `work/ai-connections-2026-11-09`, based on
`42ef0c51f80f4d1786d4c056ff0e4df95a65224a`.
Worktree: `/home/your-user/hermes-workspace/nodus-ai-connections`.
Accepted backend source revision:
[`371015ec745a82d95dfde2b00bc9f661b49cc761`](https://github.com/Lanciouss/nodus/commit/371015ec745a82d95dfde2b00bc9f661b49cc761).
This handoff's finalization changes documentation only. Fetch the working branch
without resetting, cleaning or overwriting existing frontend drafts; those drafts
were preserved and are not part of the accepted backend change.

## Coordination and scope

Backend coordinator owns backend, installer/package tests and contracts. Frontend
work is left to the other agent. Existing UI drafts in this worktree are frozen,
not endorsed or deployed; do not copy them as an approved design. Preserve the
working Nodus shell, navigation, themes, map, power controls and terminals. Read
[the existing UI baseline](UI_BASELINE_2026-11-09.md).

No backend production deployment has occurred. A passing source test or a built
archive does not enable the installed application. Do not use fake conversations
as a fallback for an unavailable connector.

## Authentication and transport

Use the existing controller client and origin-bound owner bearer session. Legacy
pairing credentials cannot use these owner-only routes. All returned private data
is `Cache-Control: no-store`. Never put credentials, prompts or connection settings
in URLs. Do not append cache-busting query parameters: these routes reject queries,
fragments and encoded aliases. Use JSON POST bodies and exact supported fields.

On 401/403 clear owner-scoped data and require the appropriate owner sign-in.
On 409 refresh/review the relevant data; do not treat a capability conflict as
logout. Never automatically retry a mutation with a newer consent revision.
On 429 show busy/retry. On 503 preserve the draft and allow explicit retry.
Discard late responses after owner/controller/device/view identity changes.

## Connection inventory and compatibility

See [full connection contract](../ai-connections-api.md).

- `GET /v1/ai-connections`
- `POST /v1/ai-connections/{id}/check` with `{}`
- `POST /v1/ai-connections/{id}/consent` with the exact body below

Envelope:

```ts
type Connections = {
  schemaVersion: 1;
  controllerId: string;
  enabled: boolean;
  connections: Array<{
    id: string;
    installationId: string;
    controllerId: string;
    deviceId: string;
    tool: 'hermes';
    connection: 'unchecked' | 'available' | 'unsupported' | 'offline' | 'incompatible' | 'stale';
    capabilities: { messages: boolean; images: false; reply: false; approve: false };
    consent: { revision: number; messages: boolean; images: boolean; scope: 'future-only' };
    captureActive: false;
  }>;
};
```

Unconfigured backend returns `enabled:false, connections:[]`. Do not fabricate
registrations or fall back to another controller's connections. Inventory does
not probe. The explicit check has a bounded caller deadline and one active check
per registry. Capabilities expire after 30 seconds; stale/offline does not mean
owner authentication expired. Show fresh state after the owner's explicit check.

Consent body (values come from the selected returned row and owner choice):

```ts
type ConsentChange = {
  expectedRevision: number;
  installationId: string;
  messages: boolean;
  images: boolean;
  scope: 'future-only';
};
```

Every accepted save advances the revision, including OFF. Rebinds invalidate old
consent. **Any workspace edit, including appearance-only changes, also invalidates
consent conservatively.** Refresh inventory and ask for renewed consent using the
newer revision; stale drafts receive `409 consent_conflict`. Do not automatically
reapply an old ON choice. Review permission separately per device/tool. OFF/revoke
must remain available when the connector is offline or its capability is stale.
Never label saved future consent as active recording: `captureActive` is always
false here.

## Durable manual review queue

- `GET /v1/ai-review-queue` → `{schemaVersion:1, controllerId, records:[...]}`
- `POST /v1/ai-review-queue` → `{schemaVersion:1, controllerId, record:{...}}`
- `POST /v1/ai-review-queue/{id}/cancel` with `{}` → single-record envelope
- `POST /v1/ai-review-queue/{id}/acknowledge` with `{}` → single-record envelope

All successful operations return 200. Create requires exact fields:

```ts
type ReviewCreate = {
  id: string;
  deviceId: string;
  deviceRevision: number;
  workspaceRevision: number; // GET /v1/account -> workspace.revision when drafting
  dueAt: number; // Unix epoch MILLISECONDS; not seconds or ISO text
  prompt: string;
};
type ReviewRecord = Omit<ReviewCreate, 'prompt'> & {
  prompt?: string; // omitted after device/workspace binding becomes stale
  state: 'scheduled' | 'due' | 'invalidated' | 'canceled' | 'acknowledged';
};
```

IDs match `[A-Za-z0-9_-]{1,100}`. Generate one ID per new intent and retain it
for retries. Device revision is the actual current workspace device revision,
not a locally inferred timestamp. Revisions are nonnegative JS-safe integers.
`workspaceRevision` is additionally required, a JS-safe integer starting at 1,
from `GET /v1/account` → `workspace.revision` at draft creation. It is returned
on every record, including terminal/invalidated records. Missing or invalid
workspace revision returns 400; a stale initial or pending create returns 409
`device_changed` without writing. Refresh and obtain renewed review; never silently
replace this revision on an old draft. Changing it under an existing ID returns
409 `review_conflict`. Exact closed-record retries keep their original revision
and status, omitting a stale prompt.
`dueAt` is a positive JS-safe integer, at most 90 days ahead at creation; past
values are immediately due. Prompt length is 1–4000 Unicode code points. Do not
count JavaScript UTF-16 code units as Unicode code points.

Exact retries return the existing record without writing. Reusing an ID with
different content returns 409. Acknowledge only works when current and due;
cancel also works for invalidated pending records. Repeated identical terminal
actions are no-ops; conflicting terminal actions return 409. Acknowledge means
reviewed, **not approved or sent to an agent**.

Important current limits:

- Any workspace edit, including appearance changes, invalidates pending intents.
  This is a conservative guard against delete/recreate reusing a device revision.
- Prompt is omitted for stale bindings. Do not keep rendering a cached prompt
  once the server returns the invalidated record.
- 128 records maximum, including closed and retired-owner tombstones. There is
  no delete/GC endpoint or automatic expiry. Full queue returns 409 `review_limit`.
- Due/scheduled is computed on API reads. There is no background delivery, phone
  notification, inference scheduler, provider usage reset detection or execution.
- Older local draft queue records lacking `workspaceRevision` fail closed with
  503; there is no migration or guessed revision backfill. No such draft was
  deployed by this work. Use fresh disposable state for fixtures, never erase
  production state to work around a schema failure.
- Prompts are saved privately in controller state when the owner creates a review
  item. There is no existing-message collection or automatic browser-local import.
- Owner account recovery hides prior-owner records. Never resurrect them from a
  local client cache. Do not expose review data through shared notifications.

## Capabilities the frontend must keep unavailable

No transcript/session discovery, conversation read, reply, image upload/download,
question/approval response, Claude/Codex connector, automatic agent launch,
execution scheduling or cross-device discovery is provided by this increment.
No route accepts a user-supplied gateway URL, socket path, ticket, API key or
profile directory. Missing features need a separate supported connector contract,
not a browser workaround or private transcript/terminal scraping.

The existing Herdr Agent Hub metadata API is unchanged; metadata is not a chat.
Use its existing versioned contract rather than inferring new conversation fields.

## Frontend acceptance checklist

- Test unconfigured/empty, owner-required, offline, stale, unsupported, busy and
  save-failed states with explicit non-production fixtures.
- Scope cached state and retained callbacks to owner/controller/device/installation.
- Verify permission review, explicit check, stale revision conflict and OFF revoke.
- Verify queue create/retry, due transition, cancel, acknowledge, stale prompt
  removal, capacity conflict and account reset using these actual HTTP routes.
- Do not claim phone delivery, live conversations, active capture or deployed
  acceptance from fixture tests or browser screenshots.

## Backend verification and publication

Parent final rerun: **234 backend tests passed** (72.104 seconds) and **48
installer/package tests passed** (3.823 seconds), with resource warnings treated
as errors. Review regressions were observed failing before fixes and passing
after. The executable scope includes device reincarnation, staged consent saves,
stale initial queue submissions, raw target/framing/logging, rollback destination
preflight and lock contention. Known inherited aiohttp AppKey/deprecation
warnings remain; no failing test is omitted.

Sanitized machine-readable proof:
[`evidence/backend-focus/verification.json`](evidence/backend-focus/verification.json).

The rebuilt backend-only archive contains 11 runtime modules and zero frontend
payloads. An isolated extracted-archive smoke exercised 19 actual HTTP requests,
including default-disabled inventory, synthetic compatibility/consent, durable
review restart/cancel and revoked authentication. All passed; no live gateway or
provider was called. Before/after checks confirm frozen UI files, installed
backend files, service identities, private routes and both health responses are
unchanged.

All independent reviews are accepted without remaining findings; see
[review closure](evidence/backend-focus/reviews.json). The last parser-privacy
regression also passed the coordinator's three-test rerun after acceptance.

Artifact: `nodus-backend-1.1.3-backend.3-linux.tar.gz`, available locally under
`/home/your-user/hermes-workspace/artifacts/nodus-backend/`.
SHA-256: `21755b32553c0491a9817ad19f6ad6940094166a73336158858e3a2f61fa1207`.
The source and installer match this verified artifact. It is not installed and
is not a published GitHub release. The exact working-branch source ref was read
back; all committed files matched, and the handoff, review evidence and API module
also matched independent GitHub API reads. `main` and staged frontend work remain
unchanged. [Backend progress](BACKEND_FOCUS_2026-11-09.md) retains the details.
