# Nodus orchestrator — refreshed Step 1 audit

Status: **audit complete; implementation not started**. This refresh inspects published source `73ce74c6a3c2ed01729adf877223b3698e6e5fb3` on `work/ai-minimal-chat-2026-11-10` and incorporates the owner's November 11 Sandbar infrastructure handoff. It does not certify the overall system as finished.

## Current owner scope and approval gates

- The coordinating agent owns end-to-end backend, frontend and integration delivery, not backend-only work. This supersedes older separate-frontend-agent role statements for this task.
- Build real functioning increments and show their actual output for editing/confirmation; no new mockup work.
- Preserve Devices, Terminal, Schedule, Settings and current AI chat behavior. Prefer added files/components/services. Any required wiring into existing entrypoints must be minimal and must not alter existing feature behavior.
- The supplied step-by-step specification requires confirmation between steps. This audit does not itself approve orchestrator implementation, paid inference, production deployment or a phone installation.
- The latest recorded Step 2 recommendation is hybrid Nodus coordination/policy plus Herdr session runtime. The new Sandbar/Hermes evidence must be incorporated into that recommendation, not treated as a replacement for verified runtime contracts.

## Source provenance and workflow

A separate checkout of the exact remote revision was used. No application source, existing handoff, production configuration, service or original checkout was edited. Only this new audit handoff and local derived graph files were added.

Ponytail was loaded. Graphify 0.9.106 ran local tree-sitter extraction with `GRAPHIFY_BACKEND=none graphify extract . --code-only`: 316 code files, 2,545 nodes, 7,560 edges. A separate local clustering pass generated `graph.json`, `GRAPH_REPORT.md` and `graph.html` without LLM labeling. No semantic extraction or cloud upload ran.

Graph queries preceded relevant source reads. `AiScreen` returned the extracted call to `AiControlsWorkspace` at `src/app/ai.tsx:4` (exit 0). `disabled_capabilities` returned the connection-service definition/caller (exit 0). `orchestrator` returned no matching node (exit 4); subsequent source search found only the unrelated laptop-terminal installer function named `orchestrate`, not an AI coordinator. No orchestrator-named paths exist under tracked `backend` or `src`.

Query logging initially proved absent. The installed CLI defaults to opt-in logging; subsequent queries used `GRAPHIFY_QUERY_LOG_ENABLE=1`, and real entries were observed in the approved local query log. Graph outputs are untracked and not ignored in this new checkout. Hook installation and integration re-registration were deferred to respect the no-code/no-tracked-change audit boundary. Full project Graphify hook setup is therefore **not complete**; refresh manually before source work. Do not commit graph outputs or change ignore rules without approval.

## Existing building blocks, verified in source

| Area | Source evidence | Reuse and boundary |
| --- | --- | --- |
| AI route | `src/app/ai.tsx:1-4`; `src/components/agents/ai-controls-workspace.tsx:31-110` | Optional AI workspace, device/owner-scoped, Chats / Providers / Reviews. Preserve feature-off behavior and existing navigation. |
| Current conversation | `src/components/agents/conversation-preview.tsx:22-63, 65-112` | Local sample conversation, timer, Updates, stop/replay and sample attachments. It is explicitly a preview, not a model/session connector. No real chat is claimed. |
| + entrypoint | `src/components/agents/ai-add-menu.tsx:14-62` | Existing conversation/provider/terminal choices. Uses `ConfirmationDialog`, not the new shared Menu. No Orchestrate action exists. |
| Controller/device transport | `src/data/controller-api.ts:30-99`; `src/data/ai-control.ts:78-104` | HTTPS pairing, owner bearer sessions, controller/remote-device mapping. AI requests require same origin, bounded bodies and schema validation. Never expose runtime sockets or keys. |
| Private AI controller routes | `backend/api.py:487-497,603-627`; `backend/ai_review_queue.py:195-238` | Separate owner-only AI routes, authorization around I/O, strict request framing and bounded controller state. Useful patterns, not a general execution broker. |
| Terminal runtime | `backend/terminal_gateway.py:71-76,79-191,195-228` | Authenticated WebSocket, PTY, fixed SSH aliases, host-key checks, deadlines and local-process cleanup. No task-folder sandbox or guaranteed remote descendant termination. Proxy client has a 30-second total timeout; do not assume it supports indefinite orchestration streams. |
| Herdr observer | `backend/herdr_readonly.py:37-55`; `backend/agent_hub_worker.py` | Pins core 0.1.18 / protocol generation 1 and allowlists hello/list/events only. No start/send/read/approve execution authority. Preserve it separately from a future executor. |
| Hermes registration/checks | `backend/ai_connection_service.py:23-24,27-65,68-140`; `src/data/ai-control.ts:4-9` | Injected server registrations and ticket provider, compatibility checks and future consent. Replies, images, approvals and active capture remain false/unavailable. |
| Manual reviews | `backend/ai_review_queue.py:203-238` | Durable owner/device-scoped create/list/cancel/acknowledge. Acknowledgment is not an execution approval or automatic prompt submission. |
| Existing power confirmation | `backend/api.py:629-678` | Exact token/device/action/parameters, two-minute expiry and idempotent request ID. Reuse the pattern, not power credentials or blanket authority. |
| Shared overlays/type tokens | `src/components/overlays/{menu,modal,overlay-runtime,overlay-model}`; `src/theme/overlay-type.ts` | Draft Menu/Modal and shared type tokens exist. Existing AI screens still use older dialogs. Historical handoff documents unresolved focus, exit-keyboard activation and pending-selection/takeover findings; they are not accepted or integrated. No fixes were made in this audit. |

## Fresh passive server checks

These are actual command results from this session, not merely inherited claims:

- Sandbar container `nodus-sandbar` is running with its existing persistent named config volume. Ports 8080, 3000, 3001 and 7681 remain bound to server loopback. Main web entry returned HTTP 200.
- Container Hermes is **v0.18.2 (2026.7.7.2)**, Python 3.11.15, OpenAI SDK 2.24.0. Its graphical driver is **cua-driver 0.8.3**. No upgrade was performed.
- Nonsecret configuration getters confirmed `model.provider=agentrouter`, `model.default=gpt-6-astra`, base URL `https://agentrouter.org/v1`, transport `codex_responses`, key reference `AGENTROUTER_API_KEY`. No provider key value was read, displayed or copied.
- The container `.env` and both recorded backup files are mode 600; the backup directory is mode 700. File modes establish Unix permission settings, not a complete credential-security review.
- Sandbar and Hermes Studio experimental directories exist. Their presence is not proof of integration, service startup or reuse readiness.
- Host `hc --version` is **0.1.18**. Host Hermes is **v0.23.0**, distinct from the container version. No core socket, session, private terminal or `hc schema` probe ran.
- Actual existing services are **power-control-api.service** and **power-control-terminal.service**, both active. `/v1/health` on API and gateway both returned HTTP 200 with `{"apiVersion":1}`. Guessed `nodus-*` service names and `/health` were incorrect; they were corrected through read-only discovery, not repaired/restarted.
- Installed `api.py`, `owner_accounts.py`, `http_security.py` and `terminal_gateway.py` each hash-match the untouched original `main` checkout. This verifies only those four modules, not the entire installed web release or physical phone.
- A local Tailscale IPv4 exists. No remote-client/mobile access test or route change was made, so cross-device access is not newly certified.

## Keys and authority

The Sandbar provider key belongs only in `/config/.hermes/.env`, referenced by its config. Existing gateway tickets are injected by an authorized server-side provider, not read from browser forms or returned in inventory. The browser may hold its own revocable Nodus owner session; it must never hold a model-provider key. Existing controller/terminal SSH key paths and owner state are separate privileged boundaries and must not become worker credentials. No credential store, private key, active chat or private desktop was opened in this audit.

## Real test output

The current published-source Node suite was rerun using the already installed dependency tree:

```sh
NODE_PATH=<original-checkout>/node_modules node --test --test-concurrency=1 tests/*.test.cjs
```

```text
tests 100
pass 100
fail 0
cancelled 0
skipped 0
todo 0
exit_code 0
```

This is frontend/source regression evidence, including current AI client/preview and existing terminal/navigation tests. It does not certify an orchestrator, live gateway/provider call, full backend suite, overlay lint, production performance or physical-phone behavior. Prior handoff suite totals were not represented as fresh reruns.

## Missing acceptance-critical capabilities

1. Durable server-side goals/plans/tasks/runs, identities, recovery and hub-and-spoke message routing.
2. Separate model settings, accessible model catalog and explicit capability-ranking policy. Catalog order/name/price is not proof of the strongest model. Worker spending must be bounded and reported, not inferred from CLI subscription access.
3. Enforced step, parallelism (default 3), worker-depth (1), task timeout and cost reservations/caps, including rejection before unaffordable calls.
4. Per-device/per-folder capabilities and OS-enforced isolation; `cwd` and instructions alone are not a sandbox.
5. Exact, expiring, single-use, state-bound approvals for destructive/irreversible operations and spending; rejection/revocation must remain authoritative during I/O.
6. Whole-run dispatch/cost cancellation and supervision of every worker/descendant, with expiring remote leases and honest unconfirmed termination under network loss.
7. Bounded durable/redacted action audit records and reconnect-safe UI state, not only status metadata.
8. Genuine Sandbar/Hermes conversation and observable browser-control integration. The supplied handoff verifies inference, terminal execution and manual Chromium viewing historically; agent-led browser/computer use remains blocked by HTTP 401 and was not retested with paid calls here.
9. Real Orchestrate + menu and slash-command entrypoints, task/worker/run view, approval Modal, always-visible kill switch, and verified 360/430-width safe-area behavior. Existing overlay draft findings need closure before reuse.
10. Harmless dry-run execution and separately approved single-device read-only acceptance, each with actual audit output.

The image-analysis tool also returned HTTP 401 on the owner's attachment in this session. Its visual contents remain unverified; no visual acceptance or guessed screenshot description is claimed.

## Next gate

Confirm this refreshed Step 1 result. Step 2 should reuse the existing Herdr research and incorporate the verified Sandbar/Hermes deployment and AgentRouter blocker, then present the ranked runtime-client / own-runner / hybrid options for confirmation before Step 3. Do not repeat setup or destroy the working container. No production deployment, inference, new agent execution, merge, release, phone installation, public-repository change, or physical power test is authorized by this audit.
