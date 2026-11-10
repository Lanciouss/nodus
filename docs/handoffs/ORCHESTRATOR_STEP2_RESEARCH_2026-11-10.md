# Orchestrator Step 2: runtime options

Status: research/design recommendation only. The owner confirmed Step 2 after the
[source audit](ORCHESTRATOR_STEP1_AUDIT_2026-11-10.md). Wait for explicit approval
of the recommendation before Step 3 implementation. No app code, running service,
provider configuration, installed runtime or GitHub visibility changed.

## Research scope and verified sources

Reviewed the official `herdrdev/herdr-core` source at
`ce81486e3d4032405060bb823687376fadaa087b` (upstream commit dated2026-11-10).
Its inspected OpenRPC schema identifies version0.1.19, protocol generation1.
This is a source inspection, not a claim that this version is installed locally
or on Debian. Nodus's existing read-only adapter pins0.1.18; preserve that adapter
and its existing runtime rather than upgrading them as a side effect.

- [README and program lifecycle](https://github.com/herdrdev/herdr-core/blob/ce81486e3d4032405060bb823687376fadaa087b/README.md)
- [Apache-2.0 license](https://github.com/herdrdev/herdr-core/blob/ce81486e3d4032405060bb823687376fadaa087b/LICENSE)
- [Security/trust model](https://github.com/herdrdev/herdr-core/blob/ce81486e3d4032405060bb823687376fadaa087b/docs/security.md)
- [API transport, events and status](https://github.com/herdrdev/herdr-core/blob/ce81486e3d4032405060bb823687376fadaa087b/schema/README.md)
- [OpenRPC method/parameter schema](https://github.com/herdrdev/herdr-core/blob/ce81486e3d4032405060bb823687376fadaa087b/schema/hc.openrpc.json)
- [Remote machines](https://github.com/herdrdev/herdr-core/blob/ce81486e3d4032405060bb823687376fadaa087b/docs/machines.md)

The public documentation site and repository link to the same core source. Some
search results describe the older `herdr` TUI with `pane.*` methods; those are not
the `hc` protocol and must not be used as its contract. Two guessed website docs
URLs were unavailable, so the linked official repository documents were read.
No installer, `hc` command, socket probe, remote machine install or model call ran.

## What Herdr supplies

- Persistent terminal holders survive viewer disconnects and core restarts.
  Kept-terminal recovery starts a fresh shell; it does not rerun a lost AI task.
- CLI and JSON-RPC expose terminal creation, sending prompts, reading output,
  waiting, interrupting, killing and subscribing to events. Relevant methods in
  the inspected schema: `terminal.run`, `.send`, `.read`, `.wait`, `.interrupt`,
  `.kill`, `events.subscribe`; remote execution/connection methods also exist.
- Parent/child programs, return notifications, templates and remote SSH-backed
  machines provide useful orchestration primitives.
- Program Status Protocol reports status; Herdr does not infer trusted completion,
  agent brands or approvals from terminal text. No report means unknown status.
- A local socket or named pipe has the owning account's command/file authority.
  There is no per-client permission broker. Sessions/templates are not sandboxes.
- On Unix, normal terminal termination can leave deliberately detached programs
  running. Removing a remote machine connection does not terminate its programs.
- State/screens/logs may contain secrets and are not encrypted by core. They must
  not be sent wholesale to Nodus clients or published in diagnostics.

## Ranked options

Effort/cost rankings below are engineering assessments, not measured benchmarks
or price quotes. Every option still incurs configured model-provider usage and
device compute/storage/network costs. Herdr's license does not include free AI
inference or supersede worker-tool subscription/usage terms.

| Rank | Option | Benefits | Cost and tradeoff | Scaling |
| --- | --- | --- | --- | --- |
| 1 | Hybrid: Nodus coordinator/policy broker with Herdr session runtime | Reuses persistence, remote transport and attach/debug facilities; Nodus owns authoritative run state, limits, approvals and routing. | Moderate custom engineering plus Herdr compatibility maintenance. Does not rebuild a terminal runtime. Isolation/usage adapters remain real work. | Begin on Debian with at most3 workers; add per-device brokers later. One coordinator enforces the global cap and durable task assignments. |
| 2 | Herdr-centric: orchestrator agent inside Herdr; Nodus as thin client | Fastest prototype; native parent/child messaging and existing human takeover. | Lowest initial demo effort, but core does not provide the requested permissions/cost/approval/depth enforcement. Adding those controls converges toward the hybrid. | Remote machines and events already help, but direct core access lets workers bypass hub-and-spoke and centrally enforced caps. Not sufficient as-is for the user's hard rules. |
| 3 | Own managed runner without Herdr | Full control over task protocol; a narrowly scoped, structured, single-tool executor can be small. | Highest effort for comparable persistent sessions, terminal takeover, reconnect/recovery and multiple CLI/device adapters. Still needs OS isolation and permission mediation. | A central queue plus per-device executors can scale, but Nodus must maintain transport, supervision and compatibility itself. |

## Recommendation: hybrid, with a narrow execution boundary

Proposed flow (not implemented):

```text
Nodus web/iPhone interface
  -> existing owner-authenticated controller boundary
  -> separate server-side orchestrator: plan, run database, limits and approvals
  -> per-device execution broker: allowlisted operations and task capability
  -> isolated worker, with Herdr providing managed session lifecycle
  -> structured results/events back to the orchestrator
```

The orchestrator is the only run coordinator. Workers receive a task-specific
device/folder capability, not a core socket, power-controller credentials or
access to other workers. A prompt saying "do not spawn" or `--cwd` alone does
not enforce worker depth, filesystem scope or hub-and-spoke communication.
Host/process/filesystem/network controls must enforce those boundaries.

Do not give an unrestricted CLI a private key or unrestricted provider network
access and then claim Nodus can enforce its spending/approval policy. Only admit
an adapter into capped real runs once its tool permissions, usage accounting,
cancellation and broker-mediated inference can meet the run contract. An
unreported capability is unsupported, not simulated success.

## Mapping the hard requirements

| Requirement | Planned responsibility and acceptance condition |
| --- | --- |
| Server-only secrets | Dedicated server credential storage; browser gets safe model options/status, never provider credentials. Worker credentials remain behind the selected adapter. |
| Separate model choices | Provider-neutral orchestrator and worker settings. Use accessible model catalog plus a provider/operator ranking policy and owner override; model names, price or catalog order alone cannot determine "strongest". Show the resolved choice before spending. |
| Hard run limits | Coordinator and broker enforce step count, global parallelism(default3), worker depth1, task deadline and reserved spend. Reject new work when any limit is exhausted. |
| Hard cost cap | Reserve a worst-case allowance before each call, bound output and reconcile reported usage. Block capped real runs if the adapter/provider cannot report or bound billable usage. Existing subscription CLI access alone is not proof of dollar-cap enforcement. |
| Scoped workers | OS-enforced assigned-folder/device access, no unrelated homes, sockets, signing keys, power keys or arbitrary outbound inference. Supported methods must be narrower than a raw shell/socket proxy. |
| Approvals | Exact proposed action/device/folder/arguments and run revision; pause until owner approves/rejects. Short-lived, single-use authorization, revalidate before execution. Natural-language claims from a worker never constitute approval. |
| Kill switch | Immediately stop dispatch/spend authorization and cancel managed work. Supervise all task processes, not only the PTY foreground group; remote workers require expiring leases and termination acknowledgement. Show unconfirmed termination honestly when a device is unreachable. |
| Audit | Durable, bounded, redacted operation records: run/task/agent, device, authorized action, time and result. Record approval identity and failures; do not copy raw credential-bearing terminal history by default. |
| Dry run first | Deterministic simulated/read-only executor and dummy principals validate the state machine without provider spend. A separately approved read-only single-device acceptance test follows; no power or destructive test. |
| Existing app unchanged | Additive optional service/adapters/UI only. Preserve the current Herdr observer and power/terminal/account flows; no production runtime upgrade or automatic model/session migration. |

## Open acceptance gates

1. Owner approval of the hybrid before writing Step 3 code.
2. Confirm available provider access and compatible worker interfaces without
   reading secrets into chat; validate catalog/usage/tool approval support.
3. Prove per-worker scope, no sibling/delegation access, process cleanup and
   deadline behavior under disconnection in isolated fixtures.
4. Research approval does not authorize installation, deployment or inference.
   Follow the owner's eventual Step 3 approval within its stated scope, without
   requesting duplicate permission for actions it already explicitly authorizes.
5. Shared Menu/Modal drafts still require their documented focus/exit/takeover
   fixes and review before the later orchestrator UI uses them.

Only this research note and context pointers changed in Step 2. No runtime tests
were appropriate for source/document research. The existing private archive and
separate public-snapshot licensing/privacy gates remain unchanged.
