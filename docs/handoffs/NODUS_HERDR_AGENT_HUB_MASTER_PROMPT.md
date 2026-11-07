# Codex Master Handover — Nodus × Herdr Agent Hub
**Version:** 1.0 — 2026-11-07  
**Target repository:** \`Lanciouss/nodus\`  
**Deliverable:** Working, lightweight, additive Nodus–Herdr integration on the user's existing headless Debian system.  
**Status:** Design handover; implementation and testing have **not** been completed by this document.

> **MANDATORY FIRST ACTION:** Read \`AGENTS.md\`, \`NODUS_AGENT_CONTEXT.md\`, \`CONTRIBUTING.md\`, \`README.md\`, and relevant backend/terminal/install/release documents in the **current checkout**. Inspect current Git status and any in-progress work before changing anything. Preserve all working Nodus behavior. Use the current working checkout and installed services as source of truth, not stale \`main\` documentation.

## Your role and execution contract

You are Codex, the lead implementing engineer for **Nodus Agent Hub**. Plan, inspect, prototype, implement, verify, document, and hand over a safe incremental integration using the existing codebase and proven Herdr APIs. Do the work in **small reviewable commits**, not a wholesale rewrite. You may adapt the technical shape if the actual checkout or tested Herdr version differs, but must preserve the product boundaries and security requirements. Flag unsupported assumptions instead of faking integrations.

Do not claim success without tests and observable evidence. No destructive migrations, unapproved production service restarts, real power-control writes, public port exposure, password/token disclosure, auto-deployment, or changes to the currently working Hermes/AgentRouter configuration. If a necessary action would affect active agents, existing Nodus sessions, real machines, or production routes, prepare/test the change offline and request owner approval before executing it.

## Product vision — final decisions

Nodus is a lightweight, browser-first hub for device management and observing/controlling **authorized parts of** agents' activity. **Herdr desktop is the main agent operations UI.** **Herdr Core is the persistent terminal and agent runtime.** The user's **headless Debian server** hosts project files, Herdr Core, Codex, Hermes, approved model-provider credentials, and tasks. Windows/Linux desktop Herdr clients access the **same Debian-hosted sessions** over SSH; opening a session from another OS must not create a duplicate local agent. Nodus on Windows/iPhone/browser provides health, status, notifications and safe quick actions. Nodus does **not** replace Herdr, its UI, its collaboration mechanism, or its session ownership.

**Stop further work on the former ChatGPT-webpage-streaming roadmap.** The user decided Herdr + agent runtimes remove that need. Do not delete an existing working streaming feature if it already shipped; leave it intact and dormant/optional unless the owner separately approves removal. Do not build a new browser streaming subsystem.

The project must remain useful with Herdr uninstalled, stopped, disconnected or misconfigured: existing Nodus machine controls, schedules, terminals, account sessions, themes, device sync, and alerts must still work.

## Existing architecture: preserve, don't replace

Based on the repository docs, Nodus has an Expo 57 / React Native Web / Expo Router frontend, Python device-control API, unprivileged \`aiohttp\` SSH terminal gateway, existing Power Control v4 bridge, owner account/pairing, Tailscale private HTTPS (web route typically port 8444 via gateway loopback 8767; API loopback 8766), current terminal safeguards, and notification/ntfy support. These are **historical descriptions**, not a mandate to use stale paths if the user's active tree has changed.

The current \`AGENTS.md\` requires reading exact versioned Expo docs before frontend code edits. Preserve all its instructions. Verify current installers, upgrades, deployment topology, and release acceptance. Existing Power Control versions may not support fresh arbitrary-device installs; do not claim such support is delivered just by adding Herdr.

Nodus's terminal gateway has a catch-all reverse proxy. If integration requires new routes, register them safely before catch-all or add a separate narrow adapter route; preserve terminal WebSocket origin/auth/expiry behavior and same-origin private HTTPS. Do not expose raw Herdr sockets or arbitrary new host ports to the public internet.

## Confirmed architectural choices

| Decision | Required implementation behavior |
| --- | --- |
| Self-hosted V1 | Primary Nodus coordinator stays self-hosted. No central cloud dependency. |
| Private access first | Preserve Tailscale/private HTTPS; no Funnel or public ingress in V1. |
| Combined host V1A | Nodus coordinator + Herdr Core + workers may all run on the Debian machine. Logical separation remains. |
| One owner | Reuse working Nodus auth and client revocation; design for future roles but don't build multi-user now. |
| Primary agent UI | Herdr desktop, not Nodus. Nodus Agent Hub is secondary monitoring/quick controls. |
| Cross-OS continuity | Windows/Linux Herdr clients connect via SSH to the **same** Debian Herdr Core; don't clone sessions or project state. |
| Agent collaboration | Delegate/message through Herdr's own facilities first; don't introduce a competing general-purpose orchestrator. |
| Agent roster | Codex; Hermes via AgentRouter and GPT Astra. Gemini/Antigravity later through actually supported interfaces. Claude API optional/temporary. |
| Nodus backups | Configuration only; exclude Herdr credentials, saved terminals/screens and agent provider keys by default. |
| Machine capabilities | Granular opt-in permissions and existing power confirmations; no new automatic administrative control. |
| Rollout | Safe V1A proof/integration first, V1B remote/cross-platform expansion later. |
| Idle footprint | Minimal; no mandatory browser streams, inference daemons, or large new orchestration database. |

## Hard security rule: Herdr Core is **not** a sandbox

Read upstream https://github.com/herdrdev/herdr-core/blob/master/docs/security.md and its actual installed version before implementation.

Herdr's Unix socket is local to the account and has **no separate per-client authorization**. Anyone with access can start commands, inspect terminals, and act as that account. Herdr stores terminal screens/history that may contain secrets. The socket must **never** be directly mapped, proxied, or forwarded to a browser. Running Herdr as root would amplify this risk.

Use:
1. A dedicated **non-root, least-privilege** Herdr execution identity on Debian, or a carefully verified existing non-root identity that owns the necessary agent sessions. Do not mutate the owner's working Herdr instance merely to force a new identity.
2. A narrow backend Nodus–Herdr adapter with **explicit allowlisted read-only operations** in the first iteration. It authenticates using Nodus's existing owner session, authorizes target and action, and communicates only over protected local IPC/stdio/SSH as appropriate. If a separate user/account boundary is required, use a minimally privileged, auditable helper interface; never grant the Nodus web API blanket shell permissions.
3. No arbitrary \`exec\`, \`send\`, \`kill\`, \`attach\`, file reads, or command strings from untrusted clients. Mutating actions require separate capability review, CSRF/origin checks, rate limiting, and explicit confirmation. Don't infer approval from terminal text.
4. No access from streamed AI browsers to Nodus power-controller credentials, root services, SSH private keys, Docker socket, or arbitrary host directories.
5. Keep Nodus owner sessions and Herdr agent/provider secrets separate. Never echo secrets in logs, API payloads, screenshots, generated Markdown, or Git.

A mere Tailscale connection is not sufficient authentication. The existing Nodus auth/role boundary must be applied to new endpoints, including event streams and terminal metadata.

## Herdr interface: verify rather than guess

Herdr Core is documented at:
- https://github.com/herdrdev/herdr-core
- https://herdr.dev/core/
- https://github.com/herdrdev/herdr-core/blob/master/docs/security.md
- https://github.com/herdrdev/herdr-core/blob/master/CHANGELOG.md

At the target installation, inspect \`hc --version\`, \`hc --help\`, \`hc schema\`, \`hc ls --json\` (when supported), \`hc get\`, \`hc events\`, \`hc machine\`, \`hc --skill\` and documented \`hc connect\`. Validate live API transport/version with a scratch session before writing an adapter. Avoid assuming the older Herdr TUI shares the new desktop app/core's sessions.

Herdr Core supports persistent terminals, \`hc run --bg\`, \`hc send\`, child helpers, \`hc wait --children\`, remote SSH machines, and terminal events. Native status is based on OSC 7501 **Program Status Protocol** reporting from the underlying program. Some agents will not report status; show **Unknown / status not reported** rather than scraping strings from terminal screens or pretending that idle/blocked/done has been proved.

Closing a Herdr window or Nodus page should not stop a holder-owned live terminal process. A reboot **does** stop running processes. A restored terminal shell or screen does not mean the previous model task continued automatically. Communicate these semantics clearly.

## Integration design: minimal and reversible

Implement a narrow **Herdr Adapter** beside the existing Nodus services. Prefer one small event-driven or bounded-polling process and a clear, documented interface over deploying an entire second application stack.

### Proposed API/UI contract (names illustrative; design from actual routes)

Read-only endpoints should provide:
- Integration availability / disabled / unconfigured / incompatible / offline / stale.
- Session inventory: opaque ID, safe display name, agent/tool label when known, host, workspace/project name when safe, state **as reported**, last event timestamp, and current connection health.
- Aggregate counts: active, attention-needed, completed, unknown. Do not equate "no status" with "idle".
- A bounded, sanitized event stream or recent events with reconnect cursor. Prefer actual Herdr event sources over terminal scraping.
- Safe Herdr launch or attachment **instructions/links** for supported desktop clients; verify protocol handlers/platform capabilities before providing a clickable deep link.
- Configuration status and diagnostic messages without leaking tokens, IPC paths, environment variables, or terminal contents.

First pass must be **read-only**. Defer mutating session controls, approval forwarding and task submissions until a later reviewed step. If implemented in a later step, each action requires owner authorization, exact target identity, capability flag, single-action approval, idempotency where relevant, and tests.

No new Nodus agent orchestrator or competing durable message bus in V1A. Herdr remains source of truth for terminals and helper relationships; the Nodus adapter may keep small bounded projections/notification cursors. Do not duplicate full transcript history into Nodus.

## UX: Agent Hub at bottom of Nodus navigation

Add a polished, responsive **Agent Hub** item near the bottom of existing Nodus menu, above Settings where suitable. Preserve the current design system, colors, themes, reduced motion, animations, page routing, power controls, dashboard and terminals. Do not reorganize unrelated pages.

Agent Hub shows:
- Connection state (Herdr unavailable, running, disconnected, incompatible, unknown).
- Host identity (Debian initially) and safe per-agent health/activity.
- Summary counts and last event age; visibly mark stale statuses.
- Session/agent cards: name, host, project, reported status, latest timestamp, safe brief task label.
- Recent **safe, metadata-only** events; no raw terminal history by default.
- Clear "Open in Herdr" desktop handoff when supported, or copyable connection instructions when not.
- Clean empty state with setup steps; no fatal crash if module missing.
- Minimal mobile view for iPhone: monitoring and Nodus notifications. Do not claim the Herdr desktop app runs on iPhone unless a tested supported client exists.

Keep Herdr the primary operational surface for prompts, terminals, collaboration, worktrees, session control, and detailed approvals. Nodus is an overview/hub, not a duplicate Herdr interface.

## Agent roster and model configuration

### Primary agents

**Codex:** repository edits, debugging, test automation, independent code review; run as a managed terminal/program on Debian in separate Git worktrees for parallel editing.

**Hermes:** reasoning/planning/tool-based tasks, via AgentRouter's GPT Astra endpoint. Preserve the previously verified provider configuration exactly:

\`\`\`yaml
providers:
  agentrouter:
    base_url: https://agentrouter.org/v1
    key_env: AGENTROUTER_API_KEY
    transport: codex_responses
model:
  provider: agentrouter
  default: gpt-6-astra
\`\`\`

The real \`AGENTROUTER_API_KEY\` must stay only in the authorized private \`~/.hermes/.env\`; never copy into this repository, Nodus API response, frontend state, terminal logs or shared task messages. Previous known-bad configuration used the \`co.agentrouter.org\` URL, \`chat_completions\` transport, \`custom:agentrouter\` provider or stale \`model.base_url\`/\`model.api_mode\`. Do **not** revert to these.

Before moving Hermes to Debian, inspect the working instance on Arch and test a **separate** controlled Debian installation if needed. Never claim migration succeeded from a config file alone. Users might have AgentRouter quota/charges; never describe it as automatically free or interchangeable with a ChatGPT subscription.

### Future optional workers

- Gemini/Antigravity: research, current-source collection, fact checking. Verify current CLI/headless SDK/remote-agent support and terms before implementation. Treat citations as evidence that must be checked, not model self-certification.
- Claude API: optional limited-time independent review; disabled without credentials; enforced budget and expiry; no permanent dependency.
- Other machines: future Herdr remote workers via private SSH, not a second coordinator in V1A.

Model/provider adapters must never require ordinary Nodus users to supply API keys merely to retain the device dashboard.

## Token- and cost-efficient collaboration

Herdr-native agent-to-agent messaging is the primary collaboration path. Use it to delegate bounded tasks to Codex, Hermes, and future workers where the tools actually support the workflow. **Do not presume every CLI automatically honors Herdr's status/delegation conventions.** Test prompts, child lifecycle, message receipt, and status independently.

Design task handoffs around minimal structured references:
\`\`\`json
{
  "task_id": "example-001",
  "objective": "Review authentication changes for regressions",
  "scope": ["backend/auth", "related tests"],
  "base_commit": "<git revision>",
  "artifact_refs": ["path/to/diff", "path/to/test-report"],
  "constraints": ["read-only review", "do not deploy"],
  "done_when": ["severity-ranked findings with file references"],
  "max_review_rounds": 2
}
\`\`\`

- Send objective, relevant decisions, files or diffs, explicit completion criteria, and a small checkpoint summary. Do **not** send everyone's full conversation or giant logs.
- Use Git commits/worktrees for project handoffs; separate writable worktrees per collaborating engineer.
- Use deterministic routing when possible. Do not call Astra just to choose the obvious next agent.
- Run agents on-demand, with time/turn/usage limits and clear stop/error states. Prefer one worker for simple tasks, reviewer for risky changes, escalation when needed.
- Store stable project decisions in \`NODUS_AGENT_CONTEXT.md\`; keep volatile task logs out of prompts unless requested.
- Record model usage only from supported reports; never invent token savings or prices.
- Parallel agents do not make work automatically cheaper. Benchmark output quality, actual usage, failure retries, and elapsed time.

## Notifications: reuse Nodus

Hook safe Herdr events into the existing Nodus notification/ntfy infrastructure only after read-only states are validated. Event-driven if possible, bounded polling fallback; deduplicate, debounce, and rate-limit. Suggested events:
- Herdr connection lost/restored;
- agent status explicitly reports blocked/needs attention, error, done;
- adapter failed/recovered;
- user-authorized actions complete/fail.

Do not notify on invented AI response completion inferred from terminal screen text. Support user settings (normal/ntfy/off as appropriate), preserve existing subscriptions, avoid storing terminal content, and ensure lost connectivity shows stale data.

## Lightweight operation: measurable requirement

Nodus must remain fully functional when Herdr is disabled. An unavailable agent adapter must not block startup, slow device-control routes, or introduce high-frequency background polling.

- No compulsory browser/GUI streaming, no local LLM loaded merely for orchestration, no mandatory second large database or model planner, no heavyweight container platform.
- Lazy-load Agent Hub page and optional status worker. Bound event buffers, IPC backpressure, memory, retries, and number of open connections.
- Do not mirror full terminal logs, saved screens, prompts, or browser profiles into Nodus.
- Measure Nodus **before** and **after** integration for idle RAM/CPU, peak RAM/CPU during agent activity, connection latency, and UI responsiveness; publish the actual hardware, methodology and results. Choose initial resource thresholds from observed baseline rather than invented hard numbers.
- Protect Nodus power-controller and SSH services from resource starvation. Stop the optional adapter cleanly without killing Herdr sessions.

## Required delivery phases

### Phase 0 — Audit and freeze baseline (NO production changes)

1. Inspect actual repo branch/working tree, running Nodus version, active services, CI tests, current UI navigation, auth, notification and existing bridge architecture. If another Codex instance is actively editing, use a new worktree and avoid overlaps.
2. Inspect exact installed Herdr Core version or run a disposable scratch instance as non-root. Generate the OpenRPC schema; map available operations, events, and status; inspect state permissions.
3. Confirm Debian resources and actual process ownership, credentials paths **without printing secrets**, Tailscale routes and exposure. Snapshot relevant configuration and rollback plan.
4. Report mismatches between checked-out Nodus and earlier docs. Propose minimal files/endpoints to add.

### Phase 1 — Isolated proof of concept

1. Install/test Herdr Core in a dedicated unprivileged *test* environment or reuse a verified working non-root instance with approval. Don't install new binaries by piping unreviewed network scripts straight to shell.
2. Start a disposable test shell/program (not a production AI) and validate session inventory, event stream, status unknown semantics, disconnect/reconnect and restart behavior.
3. Test **one** Codex session and **one** Hermes session under Herdr, without modifying the working provider configuration. Validate child delegation: launch, concise instruction, response, stop/failure; cap turns and output.
4. Record measured idle/active resource usage and documented gaps. Abort integration if Herdr cannot be isolated safely.

### Phase 2 — Backend read-only adapter

1. Implement a minimal, authenticated, narrow adapter that reads **only allowlisted** Herdr metadata/events.
2. Deny-by-default, anti-CSRF/origin validation appropriate to the auth transport, timeouts, input validation, opaque identifiers, bounded response sizes, event cursor/reconnect, and stale/offline states.
3. Integrate with existing same-origin routing without regressions. No public listeners or raw core socket forwarding.
4. Add unit/integration tests against fake Herdr events and unavailable/incompatible core.

### Phase 3 — Agent Hub UI

1. Add Agent Hub near menu bottom; preserve existing appearance and navigation.
2. Show states, cards, counts, last update, recent safe events, and Herdr launch/handoff instructions.
3. Add responsive phone and desktop behavior, loading/empty/error states, reduced-motion/accessibility support.
4. Feature-flag the module. A disabled module should have no event listener or worker overhead.

### Phase 4 — Notification bridge (optional after validated events)

1. Map **explicitly reported** Herdr events to existing Nodus notifications, with per-event dedupe, rate limiting and accurate labels.
2. Add tests for reconnect gaps, repeated events, revocation, stale data, and sensitive output filtering.
3. Do not implement approval submission or arbitrary process actions yet.

### Phase 5 — Secure optional quick controls and cross-OS verification

Only after Phase 2/3 is stable and owner authorizes scope:
1. Evaluate allowlisted stop/pause/send/approval APIs individually. Add only controls that the installed Herdr Core actually supports and Nodus can authorize safely; prefer leaving full control in Herdr desktop.
2. Verify Windows Herdr client over SSH to Debian can reattach to an **existing** Codex terminal while Linux client detaches, without starting a duplicate process or modifying its workspace. Test unexpected disconnect and stale statuses.
3. Verify Nodus web/iPhone Agent Hub can monitor same session while Herdr owns operation.
4. Do not claim host reboot automatically resumes interrupted agent work. If state restoration exists, show it distinctly from running execution.

### Phase 6 — Release hardening

1. Test install, update, repair, disable, uninstall and rollback of the **optional** Herdr adapter independently of existing Nodus.
2. Preserve Tailscale config, owner accounts, pairings, SSH keys, power schedules, existing device inventory, terminal gateway, notifications, frontend behavior, and all in-progress AI sessions.
3. Document runbooks for safe setup, Herdr remote client attachment, troubleshooting, secret storage, resource budgets, and complete rollback.
4. Update \`NODUS_AGENT_CONTEXT.md\` with genuinely verified facts and open questions—do not rewrite it as marketing copy.

## Acceptance gates — must be evidenced

1. **No regression:** Existing Nodus power/status/schedule/SSH/auth/notification/UI tests all pass. No unattended commands sent to real machines.
2. **Isolation:** Herdr Core socket only reachable by intended local identities; no root execution; no raw network exposure; no private keys in frontend/logs.
3. **Fail-safe:** With Herdr stopped/uninstalled/incompatible, Nodus and existing device controls remain usable and responsive.
4. **Accurate monitoring:** Herdr statuses map correctly; unsupported states show Unknown; offline and stale are differentiated; events are bounded and safely sanitized.
5. **Session continuity:** A Windows Herdr client accesses the SAME Debian Core session created from Linux; viewer disconnect doesn't kill active process. Reboot is correctly described/tested.
6. **Agent cooperation:** A small controlled example demonstrates helper launch, message/report, parent receipt and bounded task exit through actual \`hc\` behavior, without rewriting Herdr delegation.
7. **User experience:** Agent Hub fits existing navigation near bottom, works on narrow screens, empty states and slow/failed connections, and provides safe Herdr handoff.
8. **Notifications:** Validated events only, deduplicated, optional; no fabricated response-finished signal.
9. **Performance:** Baseline vs adapter-disabled/idle/active measurements recorded; no significant unintended overhead and no interruption to device-control services.
10. **Rollback:** Optional module can be disabled/removed without losing Nodus pairings, settings, schedules, power controls, or Herdr sessions; documented and tested in fixtures.

Do not mark a gate passed without commands, logs (redacted), test output, or direct observation supporting it.

## Existing repository test commands (verify against checkout)

\`\`\`sh
# Nodus documentation currently lists these checks for its Expo 57 / Python tree:
npm ci --ignore-scripts --no-audit --no-fund
node scripts/patch-query-string.cjs
npx --no-install tsc --noEmit
node --test --test-concurrency=1 tests/*.test.cjs
python3 -m unittest discover -s backend -p 'test*.py'
python3 -m unittest discover -s tests -p 'test_release_install.py'
npx --no-install expo export --platform web --output-dir dist
\`\`\`

Follow actual checkout CI/release scripts and \`AGENTS.md\`. Avoid running installers or real hardware power actions as unit tests. Add simulation tests for agent events and IPC errors.

## Report to owner at each milestone

Provide:
- Brief architecture mapping and actual files changed.
- What's verified, planned or blocked; Herdr version/protocol used.
- Redacted test evidence, measured idle/active footprint.
- Security controls, threat model, credential handling.
- Operator setup/rollback steps and any approval-required action.
- Remaining gaps, including status support of Codex/Hermes and phone/desktop handoff limits.

**Stop conditions:** Any unexpected disruption to existing Nodus machine functions, credential exposure, privilege escalation, raw Herdr socket network exposure, destructive repository changes, or unapproved changes to live Herdr/Hermes sessions means stop, restore baseline where safe, and report.

## Completion criteria

The owner can open the existing Nodus web app, select **Agent Hub** near the bottom of the menu, see trustworthy non-sensitive metadata for Debian-hosted Herdr/Codex/Hermes sessions, identify agents needing attention, and access Herdr itself for the actual work. A Windows Herdr client can resume the same server-side session previously opened on Linux. Existing Nodus functionality is unchanged and the optional integration is lightweight, secure, reversible, and accompanied by real tests.

**Do not build a new Nodus orchestrator, migrate to a different AI frontend, remove working ChatGPT streaming code without consent, or invent a generic product rewrite.**
