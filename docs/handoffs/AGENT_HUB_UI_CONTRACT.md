# Agent Hub — handoff for a future UI engineer

**Updated 2026-11-09. Optional UI source approved and implemented; not deployed.**

The owner renewed UI work, supplied populated app screenshots and chose AI
statistics inside the existing selected-device card. The November 8 approval
gate below is historical and satisfied for this additive UI. See
[current progress](IMPLEMENTATION_PROGRESS_2026-11-09.md) and
[the UI guide](../agent-hub-ui.md). Questions/images/approval forwarding remain
unsupported; browser-local prompt review reminders are not task submission.

Read `CURRENT_CONTEXT.md`, `NODUS_AGENT_CONTEXT.md`, `AGENTS.md` and
`docs/AGENT_HANDOFF_POLICY.md` first. The prior redesign was rejected. Preserve
the existing device dashboard, Geist typography, five themes, ambient motion,
navigation, controls, account flows and terminal exit safeguards. Inspect the
actual populated desktop and mobile app before presenting an additive proposal;
an unpaired welcome screen is insufficient. Get explicit approval for that
visible proposal before modifying frontend code.

## What the candidate backend supplies

Two owner-bearer authenticated, same-origin GETs:

- `/v1/agent-hub`: safe bounded overview and session inventory.
- `/v1/agent-hub/events`: private bounded activity with generation/cursor reset.

Use [the precise HTTP contract](../agent-hub-api.md), generated
[OpenAPI](../api/agent-hub-v1.openapi.json), [schema](../api/agent-hub-v1.schema.json)
and [synthetic cases](../api/agent-hub-v1.fixtures.json). These describe a backend
WIP, not production endpoint availability. The development fixture generator
never connects to Herdr. Do not wire `agent_hub_dev.py` into the production API.

The API reads one protected metadata file. Only the separate, optional collector
accesses Herdr. No raw core socket, command, arbitrary path or terminal stream
belongs in the browser. Disabled/missing/malformed integration must not break
the original app. Existing paired-device credentials cannot read private agent
metadata: legacy pairing returns 403; an owner session is required.

## Honest presentation

- Show Disabled, Unconfigured, Incompatible, Offline, Stale and Online distinctly.
  Stale is also an orthogonal flag on offline/incompatible data. Old retained
  sessions are last-known, not live. Surface the last observation age.
- Session labels are intentionally generic `Session`. Agent/tool/project identity
  is not supplied. Do not infer them from opaque IDs, terminal output or names.
- Status is explicitly reported `idle`, `working`, `done`, `blocked`, `error`, or
  `unknown`. Unknown is not idle. Reported done is not verified AI-task success.
  `finished` describes process lifecycle and does not imply successful completion.
- Counts describe only retained inventory, at most 64 sessions. Clearly identify
  truncation. Activity is at most 32 metadata entries, not durable history.
- Capabilities start/send/stop/approve are always false. No task entry, approval,
  execution, stop or send buttons. Blocked is not an approval grant.
- Herdr Desktop is the operational interface. No verified protocol-handler/deep
  link exists in this contract. Use a plain explanation; don't invent a URL or
  construct shell commands from DTO fields. Windows continuity is unverified.
- Private activity is not wired to shared notifications or ntfy. Do not forward it
  through the existing notification fan-out without a separately reviewed audience
  and expiry boundary.

## Fetch and lifecycle contract

Once a UI is approved, use the existing owner session and route patterns. Never
store credentials in URLs or fixture files. Stop polls and clear private view
state on sign-out/revocation/401/403, and while hidden. About five seconds between
visible polls is enough; use bounded retries/backoff. Cleanup must cancel pending
requests or reject stale results after a route/account change.

Fetch overview and activity independently. They are not an atomic transaction.
On reset, replace activity, refresh overview and save the returned generation and
cursor. Do not append/re-notify reset history. Without a generation, keep using
initial-style requests. Otherwise dedupe by generation/cursor. An empty delta is
normal. The coalesced overview may miss intermediate statuses; the retained
activity carries accepted transitions. This is monitoring, not realtime control.

Test loading, empty, slow/error, stale/offline, unconfigured, incompatible,
unauthorized, reset/delta/truncated cases; route/owner switches during requests;
reduced motion, keyboard/focus, all themes and narrow/desktop layouts. Existing
power controls and terminal navigation must continue to work with Hub absent.
Do not assert physical iPhone or Windows acceptance from browser emulation.

## Scope still pending

Backend lifecycle and optional UI/data source now have independent read-only
review. Dedicated service identity, production installation/rollback, performance
soak, real desktop handoff and phone/Windows checks remain separate gates. No provider-backed
inference, production restart, route change, account migration or release is
authorized by this handoff.
