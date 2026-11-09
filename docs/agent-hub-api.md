# Agent Hub HTTP contract — v1

Backend implementation contract for the separate frontend work. No frontend is
included here. These two GET endpoints are read-only, same-origin, bounded polls
through the existing terminal gateway. No SSE/WebSocket, cookie authentication,
provider API calls, terminal contents, remote alerts, preferences writes or quick
controls are provided.

## Authorization and transport

Both require `Authorization: Bearer <owner-session-token>`. Legacy pairing tokens
are **403 owner_required**, even when otherwise authorized for device controls.
Missing/revoked tokens and expired owner sessions are **401**. Authorization is
checked before the file read and again before the response, so a revocation that
commits during collection prevents the reply. All JSON replies (including errors)
have `Cache-Control: no-store`. No CORS access is enabled. Existing gateway forwards
Authorization; no Origin forwarding change is required for read-only bearer auth.
Do not place a token in the URL. No request may choose a socket, file or command.

## `GET /v1/agent-hub`

No query parameters. Always **200** for a valid owner even when disabled, offline
or misconfigured. DTO (TypeScript notation; no fields are omitted):

```ts
type ReportedStatus = 'idle' | 'working' | 'done' | 'blocked' | 'error' | 'unknown';
type HubConnection = 'disabled' | 'unconfigured' | 'incompatible' |
  'offline' | 'stale' | 'online';
type HubSession = {
  id: string;                // exactly 64 lowercase hex characters, opaque
  label: 'Session';          // intentionally generic, not title/argv/tool inference
  lifecycle: 'live' | 'finished';
  status: ReportedStatus;
  observedAt: number;        // local observation time, Unix seconds (fractional)
};
type HubOverview = {
  schemaVersion: 1;
  generation: string | null; // 32 lowercase hex characters; null without snapshot
  connection: HubConnection;
  publishedAt: number | null;
  observedAt: number | null; // last core observation, not AI progress/completion
  cursor: number;            // safe integer, local to this generation
  floor: number;             // oldest resumable cursor
  sessionsTruncated: boolean;
  eventsTruncated: boolean;
  sessions: HubSession[];    // at most 64; counts cover retained sessions ONLY
  counts: {
    total: number; live: number; finished: number;
    idle: number; working: number; done: number;
    blocked: number; error: number; unknown: number;
  };
  hostLabel: string;         // safe operator-configured ASCII label, default Agent host
  stale: boolean;
  capabilities: { start: false; send: false; stop: false; approve: false };
};
```

No tool/provider/project/PID/terminal address/core ID/hostname/cwd/argv/title/text
fields. Display unknown agent identity and project rather than inventing them.
There is no deep link or verified “Open in Herdr” URL in this release; use a plain
explanation that complex operations belong in the independently configured client.
`done` is an explicit Program Status Protocol report, **not verified AI task
success**. `finished` only means terminal process lifecycle; exit code zero never
sets status `done`. A session with no recognized status is `unknown` (display
“Unknown”), not idle. `blocked` and `error` are useful attention filters but are not
approval requests and confer no capability to approve anything.

### Connection semantics

- `disabled`: API configuration absent, or `{ "enabled": false }`. No collector
  started by API, no core socket lookup, no background Agent Hub thread/timer.
- `unconfigured`: invalid/insecure configuration or malformed/untrusted snapshot.
  No diagnostic paths, tokens or raw error messages are returned.
- `offline`: configured snapshot absent, or collector observed transport failure.
- `incompatible`: core hello not exactly reviewed `0.1.18` / generation `1` /
  unframed protocol, or explicit unsupported-generation response.
- `stale`: snapshot said online, but publication is older than 30 seconds or last
  core observation is older than 45 seconds.
- `online`: validated fresh metadata; not a statement that an AI is productive.

`stale` is orthogonal: an offline/incompatible snapshot may also be stale. It is
true without a usable observation, including disabled/unconfigured. A valid old
snapshot retains its sessions; render those as last-known and clearly stale.
Absent/invalid snapshots return empty sessions/counts, zero cursor/floor,
false truncation flags and null generation/timestamps. The root reader does not
cache private metadata across requests or fall back to a previous malformed file.

## `GET /v1/agent-hub/events`

No query on first poll; thereafter use exactly
`?generation=<32-lowercase-hex>&cursor=<canonical-nonnegative-integer>`.
Both parameters or neither. No duplicates, leading zeros (except `0`), signed,
fractional, unsafe integers, unknown parameters or more than 160 query characters.

```ts
type HubEvent = {
  cursor: number;
  type: 'created' | 'restarted' | 'status' | 'finished' | 'lost' | 'removed';
  sessionId: string;        // same opaque 64-hex ID, may refer to a removed session
  status: ReportedStatus;  // explicit projected status when observed, else unknown
  observedAt: number;
};
type HubEvents = {
  schemaVersion: 1;
  generation: string | null;
  connection: HubConnection;
  stale: boolean;
  cursor: number;
  floor: number;
  eventsTruncated: boolean;
  reset: boolean;
  events: HubEvent[];       // at most 32, oldest first
};
```

`reset=true` on initial request, new generation, cursor below retained floor, or
cursor ahead of current snapshot. Replace the local event list (do not append or
re-notify historical entries), refresh overview, then remember the returned
`generation` and `cursor`. Without a generation, continue initial-style polling.
With `reset=false`, append only returned events; dedupe by `(generation,cursor)`.
A caught-up cursor returns `events: []`. Local cursors count safe projected events,
not raw Herdr sequence numbers. Heartbeats and ignored metadata never produce an
activity entry; consecutive unchanged status reports are deduplicated. Reconnect
and missed-event resnapshot rotate generation, salt/IDs, inventory and event ring.
No durable history or exactly-once delivery is promised. Never treat a reconnect
snapshot's old status as a new attention notification.

Recommended client policy: poll while visible about every 5 seconds; stop on
sign-out/401/403 and while hidden; clear local private state on sign-out. Back off
on errors. Preferences may remain local UI settings. Fetch overview and activity
independently and reconcile generations; they are not an atomic two-request
transaction. Processing is capped at 20 messages/second; file publication is
coalesced during activity, and idle updates follow the core heartbeat (about 15
seconds), so this is monitoring rather than a realtime control surface.

## Errors and unsupported operations

Errors use existing `{ "error": { "code": string, "message": string } }`.
Invalid queries: **400 invalid_input** with generic message. Known endpoints with
POST/HEAD/PUT/PATCH/DELETE/OPTIONS: **405 read_only** after authorization; HEAD has
no body. Unknown subpaths (including start/send/stop/approve/preferences): **404
not_found**. Unimplemented HTTP verbs may be rejected by the base HTTP server.
Existing controller request concurrency limits still apply (**503 busy**).
If the optional Python module itself is absent, the API still starts and device
controls work; authenticated Hub GET requests return **503 module_unavailable**.
No Agent Hub events are inserted into `/v1/notifications`, stored in owner account
state or forwarded to ntfy/any external publisher.

See [historical backend implementation handoff](handoffs/history/backend-draft/AGENT_HUB_BACKEND_IMPLEMENTATION.md)
for setup, trust boundary, verification and remaining release gates.

Current machine-readable schemas, OpenAPI and synthetic cases:
[wire-contract artifacts](api/README.md). Resume work from
[the current handoff](handoffs/CURRENT_CONTEXT.md). The lifecycle tool is implemented
and independently reviewed in source; no production integration is enabled.
