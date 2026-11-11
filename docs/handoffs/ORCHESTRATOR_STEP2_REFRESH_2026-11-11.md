# Nodus orchestrator — Step 2 runtime decision

**Status: research complete; hybrid recommended, awaiting Step 3 approval.**

The owner confirmed the refreshed Step 1 audit. This step updates the earlier runtime comparison using current official sources and the verified existing Sandbar/Hermes deployment. No application code, installed runtime, provider configuration, existing container, network route or production service was changed. No live agent-runtime provider-inference test, active chat access, browser-control attempt or physical-device action ran.

## Recommendation

**Use a thin Nodus server-side coordinator/policy service around existing agent runtimes: Hermes for agent reasoning/tools/context, Sandbar for isolated visible desktops, and Herdr for managed terminal lifecycle/collaboration where its adapter is supported.**

Nodus owns the goal/run/task ledger, limits, exact approvals, hub-and-spoke routing and the user-facing controls. It does **not** become a second general-purpose AI agent runtime, browser implementation or replacement terminal application. Herdr is one supported integration, not a mandatory parent of every independent tool.

Preserve the current Sandbar container and its chat/configuration. Its kill switch must never become the new run's kill switch. New execution must use separately owned, bounded worker identities/resources; otherwise stopping a run could destroy an existing chat or unrelated task.

## Ranked options

These ranks and relative effort estimates are engineering judgments, not measured performance or vendor price quotes. All choices still consume the configured provider's available resources; runtime licenses do not supply model access. Herdr is Apache-2.0 and Sandbar is MIT.[11][17]

| Rank | Option | How it helps | Cost/tradeoff | Scaling |
| --- | --- | --- | --- | --- |
| **1** | **Hybrid: Nodus policy/control service + Hermes/Sandbar/Herdr adapters** | Reuses existing reasoning, sessions, desktops and terminal runtime. A small authoritative broker enforces the requested rules rather than relying on agent instructions. | Moderate integration effort: durable state, isolation, approval and provider-accounting adapters. Lowest duplication for the complete requested feature. Provider usage remains variable; no dollar estimate is justified yet. | Start on Debian with one validated runtime adapter. Global worker cap defaults to 3 across all devices; add per-device brokers without moving the coordinator onto clients. |
| **2** | **Herdr-centric: Nodus as a thin Herdr client** | Fastest managed-terminal integration: launch, prompt, inspect, wait, attach and native parent/child signaling. Existing Sandbar remains the separate desktop runtime. | Lowest initial terminal-integration effort, but Herdr explicitly lacks the permission broker and sandbox. Adding enforceable caps, approvals, scoped workers and isolation converges toward option 1. Not sufficient as-is. | Native remote machines combine terminal lists/events, but direct core access gives account-wide authority. Each device still needs a narrow execution boundary. |
| **3** | **Small own runner, without Herdr** | A narrowly allowlisted single-device read-only executor is small. Full control over its task protocol. | Highest maintenance for feature-equivalent persistent interactive sessions, attach/reconnect, cross-platform cleanup and collaboration. Does not avoid the need for permissions, accounting or existing Hermes/Sandbar adapters. | Central queue and per-device executors can scale, but Nodus would own more runtime supervision/transport. Not recommended while suitable runtimes already exist. |

The reuse rationale for managed terminals and remote transport comes from Herdr's API and machine contracts; the security limitation is explicit, not an inferred bug.[5][6][7]

## What the current sources actually establish

### Herdr

Current inspected upstream revision is `de97ea5ba5d6877a5e082316b4a1a5b4918e861f`, whose checked-in OpenRPC schema identifies **0.1.20 / protocol generation 1**.[10] This supersedes the earlier research snapshot at 0.1.19. The server's previously verified installed binary remains **0.1.18**; no upgrade ran. Nodus's existing metadata observer is pinned to 0.1.18 and must be preserved.

The schema contains `terminal.run`, `terminal.send`, `terminal.read`, `terminal.wait`, `terminal.interrupt`, `terminal.kill`, `events.subscribe`, `doc.get` and `doc.set`.[10] These are `terminal.*`, not the older separate TUI's `pane.*` API. New adapters must negotiate the selected runtime and verify the actual compatible contract; current upstream source is not proof of installed support.

Important boundaries:

- A core restart can preserve holder-owned programs; lost kept terminals recover a **fresh shell**, not a rerun/resumption of the original AI task. Reconnect requires a new event snapshot because sequence numbering restarts with the core process.[5][6]
- **Wait timeout is not a task deadline.** `terminal.run` only applies its timeout to the wait path; the runtime hands back control/output rather than implementing Nodus's compulsory whole-task termination. The broker needs its own deadline and supervision.[14]
- Core socket clients have the core account's command/file/terminal authority. Sessions, templates and `cwd` are not security boundaries. Workers must not receive unrestricted core socket access.[5]
- Native status is program-reported, not inferred from screen text. Terminal exit, task completion, model success and approval must remain separate states.[6]
- Remote disconnection does not stop a program; removing a machine connection does not stop its remote terminals. Never report all workers terminated from a local socket/SSH disconnect.[7]
- Core document CAS is useful for client data, but account-wide core authority makes it unsuitable as the sole protected approval/spend ledger. Keep authoritative run/approval/budget state in the Nodus service.[5][6]

### Sandbar

The inspected source is `47a39acf55bd6864da5314a859ee4cc76cf533e9`. The existing single desktop container remains the proven local baseline; it is not a proven multi-agent fleet.

The source also contains a separate optional fleet control plane, with authenticated computer list/create/start/stop/delete routes. Its computer response includes a control token; a future Nodus adapter must not forward that raw object or token to browsers.[16] This is source evidence, not proof that the fleet platform is deployed or operational on this server.

The Desktop control API supports screenshot/input/bash operations but is disabled without its server-side `SANDBAR_TOKEN`. The Window/health surfaces are separate from control authorization. A successful Window load therefore does not prove authenticated control access.[8][15]

Sandbar explicitly documents that headless/API runs lack the ordinary interactive execution approval gates. A generic token is not an exact action/folder/device approval, task sandbox or billable-usage cap; do not expose raw `/bash` as the orchestrator's worker API.[8][15]

Existing desktop/terminal URLs, localhost iframe dependencies and optional basic authentication need an explicit authenticated viewing contract before integration. Do not guess that a path-rewriting reverse proxy will preserve Selkies/ttyd, copy runtime tokens into the bundle or enable unauthenticated desktop access as a shortcut.[8]

### Hermes and AgentRouter

Hermes's current authoritative ACP documentation offers structured session/model/prompt/cancel, tool events and dangerous-terminal permission requests over server-side JSON-RPC stdio. Its cwd selection is not an OS sandbox, and documented session persistence does not prove interrupted tasks automatically resume.[1] The installed Sandbar v0.18.2 CLI does expose `hermes acp --help`, as checked in this step; adapter dependency checks and exact session/event/approval compatibility were **not** exercised. Modern documentation must not be treated as proof that every current field exists in that pinned build.

Current observer hooks can supply correlated provider/tool/approval events, but callbacks are **fail-open**. They are telemetry, not the sole mechanism for enforcing a hard spending or permission limit.[2] Use a broker-controlled request/execution boundary and deny unsupported live capabilities.

AgentRouter's own Hermes documentation advertises a different custom-provider/chat-completions configuration from the existing working named-provider `codex_responses` setup. Its Codex guide documents Responses and dynamically changing model availability.[12][18] These are different contracts, not permission to replace the proven existing config. The generic documentation does **not** diagnose this account's browser/computer-use HTTP 401. No workaround, client spoofing, provider switch or live-runtime model call was attempted.

The provider states quotas/model availability/rate limits can be dynamically adjusted and that enforcement details are not fully disclosed.[19] Therefore a successful model listing or a previous successful reply is not a permanent availability guarantee. Live adapters require legitimate supported-client access, bounded output, reliable usage/accounting and separately authorized compatibility tests. Missing or unbounded usage means **real capped runs unavailable**, not a guessed zero cost.

## Proposed responsibilities — not implemented

```text
Nodus existing web / phone interface
  -> owner-authenticated, narrow Nodus orchestrator service on Debian
       durable run/task/approval/budget/audit state
       separate orchestrator and worker model choices
       dispatch cap, depth cap, deadlines, cancellation
  -> scoped per-device execution broker
  -> supported existing runtime adapter
       Hermes: reasoning / tools / context
       Herdr: managed terminal lifecycle / parent-child facilities where used
       Sandbar: separately owned visible desktop / isolation resource
  -> bounded structured results/events back to the same coordinator
```

No worker-to-worker endpoints or shared unrestricted runtime sockets. Agents may propose plans/actions; they may not create their own authority. Preserve existing account, device, schedule, power, terminal and chat behavior. New UI wiring belongs to the separately confirmed Step 4 and uses the existing shared components after their draft findings are fixed and reviewed.

### Enforceable acceptance conditions

| Requirement | Planned enforcement / proof |
| --- | --- |
| Secrets | Provider and runtime credentials remain in protected server storage. Browser gets safe capabilities/model options and its own revocable owner session only. Workers cannot directly reuse the existing Sandbar `.env` or bypass spend mediation. |
| Model choices | Separate provider-neutral orchestrator and worker settings. Resolve a current accessible catalog against an explicit capability-ranking policy; show the chosen model. If no trustworthy ranking exists, require a choice rather than equating price/catalog order/model names with strongest. No hardcoded model names. |
| Limits | Validate and transactionally reserve before dispatch/calls. Default 3 globally active workers, depth 1, bounded steps and task deadlines. Distinguish concurrency backpressure from exceeding the run's total limits; a fourth active worker must never be spawned. Stop on a violated/exhausted hard run limit with an explicit reason. |
| Cost | Reserve a verified worst-case allowance before inference and reconcile actual reported usage, including retries/auxiliary/worker calls. Block real execution for an adapter that cannot enforce the allowance; post-hoc telemetry is not a cap. |
| Worker scope | Broker-issued task/device/folder capability plus OS-enforced process/filesystem/network boundary; no sibling homes, existing runtime sockets, provider secrets, host Docker socket or power keys. Restrict delegation capability and process creation, not merely prompts. |
| Approvals | Bind exact action/device/folder/arguments and run revision; short-lived, single-use, revoked/changed-state checks immediately before execution. Spending and destructive actions pause the run for Approve/Reject. An agent's text and review acknowledgment never count as consent. |
| Stop | Revoke dispatch and spending immediately; stop all owned task resources/descendants with bounded local supervision and remote expiring leases. Show confirmed stopped versus cancellation pending/termination unconfirmed under network loss. No instantaneous remote-termination claim without acknowledgment. |
| Audit/recovery | Durable bounded redacted action records and state transitions with agent/task/run/device/time/result; transactional revision checks, idempotency and restart recovery. Reattach to a surviving owned runtime when supported; never silently start duplicate inference. |
| Dry run | First executable proof is deliberately simulated/read-only and explicitly labeled dry run, with real persisted API/run/audit behavior. No provider spending, host changes or invented live chat results. |
| Read-only acceptance | Next separately confirmed proof is one allowlisted read-only task on one assigned device/folder. Browser/model-driven proof remains a separate unsupported gate until the 401 is resolved legitimately. |

A minimal server implementation can use the existing Python conventions and standard-library durable storage rather than adding a second broad framework. This is a design choice for the next approved step, not a delivered service.

## Step 3 approval scope proposed

Approve the hybrid and implementation of the **additive server-side service in an isolated development checkout/runtime**, beginning with a real dry-run API and durable audit output, then completing the scoped policy/adapter contracts with strict tests. Existing runtime source and services remain untouched. Keep unsupported provider/desktop capabilities explicitly unavailable until their real proofs pass.

This does not request permission to merge, recreate the existing Sandbar container, upgrade Herdr/Hermes, change Tailscale routes, inspect private chats, run paid inference or deploy over the current app. Those actions stay separate unless explicitly included in a later approval. After Step 3, show exact service/test/audit output and wait before Step 4 UI implementation.

## Research verification

- Local, separate, code-only Graphify graphs were built for the pinned Herdr and Sandbar snapshots; Nodus's graph was refreshed. No semantic LLM extraction or cloud upload occurred. Query logging entries were observed for all three separate corpora.
- Relevant graph queries preceded source reads. Ambiguous Herdr kill/openrpc queries were narrowed using returned source identities; source and schema data were inspected directly. No graph edge was treated as proof of runtime acceptance.
- The 0.1.20 schema was parsed and the required method names checked programmatically. The extracted contract artifact explicitly marks `execution_test=false` and `installed_core_upgraded=false`.
- Official citations were registered before drafting and supplied with verbatim evidence. Citation validation and a scoped documentation diff check are required before publication.
- No code tests or live runtime-control tests were appropriate for this research-only step. The 100 passing Node tests belong to Step 1; they are not a new Step 2 result.
- A bounded independent requirements review was attempted, but its model provider returned a token-rate limit and no review verdict. Source/citation checks passed; independent architectural acceptance remains unavailable. This is documented research for owner approval, not an independently accepted implementation.

Only this new research handoff and local research evidence/derived graphs were added. Existing application source and `main` remain protected. **Wait for the owner's hybrid/Step 3 confirmation.**

## Sources

[1] https://hermes-agent.nousresearch.com/docs/developer-guide/acp-internals
[2] https://hermes-agent.nousresearch.com/docs/developer-guide/observer-hooks
[5] https://github.com/herdrdev/herdr-core/blob/de97ea5ba5d6877a5e082316b4a1a5b4918e861f/docs/security.md
[6] https://github.com/herdrdev/herdr-core/blob/de97ea5ba5d6877a5e082316b4a1a5b4918e861f/schema/README.md
[7] https://github.com/herdrdev/herdr-core/blob/de97ea5ba5d6877a5e082316b4a1a5b4918e861f/docs/machines.md
[8] https://github.com/jdrolls/sandbar/blob/47a39acf55bd6864da5314a859ee4cc76cf533e9/desktop/README.md
[10] https://github.com/herdrdev/herdr-core/blob/de97ea5ba5d6877a5e082316b4a1a5b4918e861f/schema/hc.openrpc.json
[11] https://github.com/herdrdev/herdr-core/blob/de97ea5ba5d6877a5e082316b4a1a5b4918e861f/LICENSE
[12] https://agentrouter.org/docs/codex.html
[14] https://github.com/herdrdev/herdr-core/blob/de97ea5ba5d6877a5e082316b4a1a5b4918e861f/crates/herdr-core/src/api/run.rs
[15] https://github.com/jdrolls/sandbar/blob/47a39acf55bd6864da5314a859ee4cc76cf533e9/desktop/root/usr/local/bin/sandbar-control-api.py
[16] https://github.com/jdrolls/sandbar/blob/47a39acf55bd6864da5314a859ee4cc76cf533e9/platform/src/server.ts
[17] https://github.com/jdrolls/sandbar/blob/47a39acf55bd6864da5314a859ee4cc76cf533e9/LICENSE
[18] https://agentrouter.org/docs/hermes.html
[19] https://agentrouter.org/docs/terms.html
