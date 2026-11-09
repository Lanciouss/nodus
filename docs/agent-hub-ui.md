# Optional Agent statistics UI

This source candidate is not deployed. Build with `EXPO_PUBLIC_AGENT_HUB=1` to
include the global **AI** tab and the third **AI stats** device action. Without
the flag the existing four tabs and two device actions stay in place; no Hub polls run.

1. Sign in to the controller's owner account on its own app address.
2. Select the controller on Devices and choose **AI stats**. The anchored card
   shows one compact working/attention line without moving the topology. Unknown and
   the other retained counts remain in the full statistics popup.
3. Choose the **information button** for connection freshness, retained session/status/process
   counts, filters and recent metadata activity. Lists initially show eight items.
4. Open **AI** in navigation to select a device and switch between Conversations,
   Attention and Tools. Only Herdr metadata is connected by the reviewed adapter.
   Conversation history, questions, recording, detection of Claude/Hermes/Codex
   and image exchange are clearly unavailable until supported connectors exist.
   The Tools list describes connection gaps; it is not an inventory of detected apps.

Nodus is the unified interface; Herdr is one source rather than the source of truth.
This is the owner's latest correction. See the [updated integration contract](handoffs/UNIFIED_AI_WORKSPACE_2026-11-09.md).

No linked Agent host means no statistics for that selected device. A laptop's
reachability or SSH connection does not make it an Agent host. Current collection
is controller-host only; there is no reviewed remote-device collector mapping.
Owner sign-in and a separately provisioned collector are required. Existing power
controls, pairing and terminal access remain independent.

## What is available

- Explicit reported status and process lifecycle, at most 64 retained sessions.
- At most 32 recent metadata events, generation resets, stale/offline indicators.
- Same-origin owner-bearer GETs, 5-second focused visible polling with bounded
  retries, a 10-second timeout, response size/schema bounds and cleanup.
- Local prompt review reminders: up to 16 per browser/owner/controller/device,
  up to 4,000 characters each, explicit local review time, review/copy/mark-reviewed
  and confirmed removal. Browser storage errors preserve the original data.

Reminders appear when their panel is reopened, including overdue reminders.
They do not notify in the background, sync between clients, detect provider limit
resets, select an executable session, or submit prompts. They are not a durable
server scheduler. Do not include credentials in saved text.

## Requested capabilities not available yet

Questions and image exchange require a structured conversation connector. The
metadata adapter exposes no question IDs, attachments, approval requests, model
usage/cost, reset timestamps, CPU or memory. Unknown values are never replaced
with fabricated names, zeros or estimates. “Blocked” does not mean permission to
approve; “Done reported” does not verify task success.

Auto-confirm stays off because no safe request types are allowlisted. The owner's
policy is allowlisted low-risk requests only, with shell commands, file changes
and external actions always requiring review. The next connector must supply
stable session/request identity, bounded image transfer, explicit capability and
expiry checks, per-action authorization, replay/idempotency protection, usage-reset
signals where supported, and tested cancellation. Do not proxy the raw Herdr
socket or scrape terminal text to implement these features. No inference is run
by the current UI.

## Development checks

Use the existing locked dependencies. No additional library is needed.

```sh
node --test --test-concurrency=1 tests/*.test.cjs
npx --no-install tsc --noEmit
EXPO_PUBLIC_AGENT_HUB=1 npx --no-install expo export --platform web --output-dir dist
```

`scripts/check-agent-hub-ui.py OUTPUT --hub --node /path/to/node` runs an offline
Linux bubblewrap export/typecheck with existing dependencies mounted read-only.
Omit `--hub` for the default-off build. `scripts/preview-agent-hub.py WEBROOT`
serves loopback-only synthetic devices and contract scenarios; use its printed
`/__preview__` page. It has no provider, SSH, machine or publisher access. Never
use that fixture server as a deployment server or copy its synthetic sign-in data.

Design keeps the established Geist type scale, five themes and ambient wave
identity. Fill and restrained shadows separate surfaces. The compact card preserves
map geometry; a bounded popup owns detail scrolling. Motion follows existing
transform/opacity page and panel transitions, with reduced-motion fallbacks.

## Actual UI previews

These are captures of the running app with synthetic devices, not live agent data.

![AI tool connections, synthetic phone preview](images/unified-ai-preview.png)

![Selected-device statistics preview](images/agent-stats-preview.png)

![Account setup with minimal header navigation](images/account-setup-preview.png)
