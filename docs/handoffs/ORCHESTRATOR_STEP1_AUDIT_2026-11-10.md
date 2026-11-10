# Orchestrator: Step 1 source audit

Status: audit only. No orchestration code, inference, deployment or live-device
test. The owner requires confirmation after every step. Next is Step 2 research
and ranked options, only after confirmation; do not jump to implementation.

## Existing building blocks

| Area | Implemented source | Reuse and boundary |
| --- | --- | --- |
| AI tab | `src/app/ai.tsx`, `src/components/agents/ai-controls-workspace.tsx` | Selected-device workspace; Chats, Providers, Reviews. Device and owner scoped. Optional `EXPO_PUBLIC_AGENT_HUB=1`; default off. |
| Chat preview | `conversation-preview.tsx`, `src/domain/ai-preview.ts` | Explicitly local sample messages, static images, timer, updates, stop/replay. It is not a connected model session, transcript store or execution engine. |
| Controller transport | `src/data/controller-api.ts`, `ai-control.ts`, `owner-context.tsx`, `backend/api.py` | Private same-origin HTTPS, pairing, revocable owner sessions, schema validation, no-store responses and bounded requests. Private AI routes require owner access. |
| Terminal | `backend/terminal_gateway.py`, `src/components/terminal/terminal-workspace.tsx` | Authenticated WebSocket, PTY, fixed SSH aliases, strict host verification, terminal tabs, exit guard and timeouts. Interactive shell authority is not a task folder sandbox. |
| Herdr observer | `backend/herdr_readonly.py`, `agent_hub_worker.py`, `agent_hub.py` | Narrow hello/list/events reader and bounded safe status projection. Start/send/stop/approve capability flags are false. No transcript reading or arbitrary socket proxy. |
| Hermes connection | `backend/ai_connection_service.py`, `hermes_gateway_probe.py` | Server-injected registrations/tickets, bounded compatibility checks, future recording consent. Capture inactive; no live reply/image/approval operation. |
| Manual reviews | `backend/ai_review_queue.py` | Durable owner/device-scoped prompts, revision checks, due/cancel/acknowledge states. Acknowledging a review never authorizes execution. No automatic submission or usage-limit reset detection. |
| Power confirmations | `backend/api.py:629` | Prepare/execute, token-bound two-minute confirmation, idempotent request ID. Useful pattern, not a general orchestrator approval engine. |
| Isolation/lifecycle | `backend/nodus-agent-hub-worker.service`, `agent_hub_install.py` | Optional metadata service and reversible installer templates. Installer lifecycle does not mean worker-agent lifecycle. Its read-only Unix-socket-only service cannot perform model calls. |
| Overlay foundation | `src/components/overlays/`, `src/theme/overlay-type.ts` | New unused Menu/Modal/type draft from the earlier prompt. Not screen-integrated or accepted yet. See continuation for unresolved keyboard/lifecycle checks. |

## Credential locations, without reading credential values

- The documented Hermes provider secret belongs in `~/.hermes/.env`, referenced
  through `AGENTROUTER_API_KEY` and provider configuration. That is a local
  provider configuration, not proof that a Debian orchestrator has been provisioned.
- Hermes gateway tickets come from an injected server-side ticket provider.
  They are not accepted from browser forms or returned in the inventory.
- SSH configuration/known hosts live under `/etc/power-control-terminal/`;
  controller/laptop private keys are under `/var/lib/power-control-terminal/`.
  They must not be reused as blanket agent permissions.
- Owner password digests, pairing/session state and notification configuration
  are controller-side state. The app necessarily holds its own revocable bearer
  session; that is distinct from a model-provider API key.
- Existing Claude/Codex installations may have their own credential stores.
  This audit did not open them, inspect `.env`, read private keys or copy tokens.
- `EXPO_PUBLIC_AGENT_HUB` is a nonsecret build flag. No orchestrator provider
  credential/model-management service or frontend secret configuration exists.

## Missing for the requested feature

1. Separate server-side run coordinator with durable goal/plan/task/run state,
   recovery rules, worker adapters and hub-and-spoke message routing.
2. Separate orchestrator/worker model settings, provider catalog/access checks,
   selection policy, usage accounting and enforced spend reservations/caps.
3. Enforced step/task/depth/parallelism/time limits, including default three
   workers and preventing workers from spawning independent child workers.
4. Worker identities, device/folder capabilities and OS-enforced execution
   isolation. A working directory and an SSH alias alone do not restrict access.
5. Durable action-specific approvals bound to exact device/folder/action and
   current run state, plus expiry, replay protection and revocation.
6. Whole-run cancellation and remote termination confirmation. Current gateway
   cleanup kills its local SSH process group; detached remote jobs can survive.
   Network loss means instantaneous verified termination cannot be assumed.
7. Orchestration-specific audit records, redaction/retention, run progress/events
   and reconnect behavior. Existing status events are not a complete action log.
8. Dry-run executor and explicit single-device read-only acceptance fixtures.
9. Orchestrate menu/command, run/worker/plan UI and approval dialogs using the
   accepted shared components once their earlier foundation is finished.

## Safe next step

Wait for the owner to approve Step 2. Then research current official herdr-core
interfaces/licensing and compare runtime-client, own-runner and hybrid options.
Do not run host `hc schema`: the previously inspected version can autostart its
core and recover terminals. Use source/docs and disposable isolation.

No provider inference, terminal command, physical power action, source deployment
or GitHub visibility change was performed for this audit. Previous in-progress
UI/public-snapshot work is separately documented and must not be mistaken for an
implemented orchestrator.
