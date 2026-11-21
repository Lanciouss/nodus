# NODUS_AGENT_CONTEXT.md

> **Current direction, November 21, 2026.** [Power Control redesign proposal](docs/handoffs/POWER_CONTROL_REDESIGN_2026-11-21.md).
> The owner redirected the product toward computer power management. Pause AI
> and orchestration work. The prototype is ready for design review before any
> client or controller changes. Earlier checkpoints below are historical.

> **Latest: orchestrator Step 2 research complete, hybrid recommended.** See
> [runtime options](docs/handoffs/ORCHESTRATOR_STEP2_RESEARCH_2026-11-10.md),
> [source audit](docs/handoffs/ORCHESTRATOR_STEP1_AUDIT_2026-11-10.md) and
> [UI/public-snapshot continuation](docs/handoffs/AI_MINIMAL_CHAT_2026-11-10.md).
> Wait for explicit Step 3 approval. No orchestration service exists or was run.
> Minimal local chat preview is implemented; shared overlays remain unused WIP.
> Keep this repository private: a separate clean public snapshot was approved;
> historical personal metadata and publication/license gates remain unresolved.

> **Latest: supported AI frontend integration is source/fixture accepted.**
> The owner approved extending the existing Nodus interface. Connection checks,
> future recording permission and durable manual reviews now consume the accepted
> backend contract; live conversations/capture/execution remain unavailable.
> See [frontend continuation](docs/handoffs/AI_SUPPORTED_FLOWS_2026-11-09.md).
> Branch `work/ai-supported-flows-2026-11-09`; default off, not deployed/merged.
> 94 frontend + 73 focused backend tests, both exports, TypeScript, lint and scoped
> browser checks passed. Existing UI/native shell and installed services preserved.
> Published source `cb318f2a318f7822fd6258e239193a9e1c77f0af`; GitHub CI
> run 42645481674 passed backend and both frontend flag jobs.

> **Backend coordinator complete; a separate agent owns frontend.**
> Accepted backend source `371015ec745a82d95dfde2b00bc9f661b49cc761` is published
> and remotely verified on `work/ai-connections-2026-11-09`. Start from the
> [frontend integration handoff](docs/handoffs/FRONTEND_BACKEND_CONTRACT_2026-11-09.md)
> and [backend verification](docs/handoffs/BACKEND_FOCUS_2026-11-09.md).
> Existing UI/native/design drafts, installed app, services and `main` are unchanged.
> Production deployment and live conversation/capture/execution remain separate
> gates; do not present unavailable backend capabilities as functioning controls.

> **Latest design decision:** follow the existing built Nodus interface, not the
> rejected stacked AI page or separate mockups. The repo already supplies mobile
> captures in `docs/images/` and matching production components. See the
> [verified UI baseline](docs/handoffs/UI_BASELINE_2026-11-09.md) for the deployed
> motion branch and existing build-11 phone shell. Preserve them; source tests
> and successful builds are not visual approval or deployment permission.

> Living, concise project memory for Codex, Hermes/Astra, and other authorized coding agents.
> Updated: 2026-11-09. **Architecture target, not proof of production acceptance.**
> **Resume here:** [CURRENT_CONTEXT.md](docs/handoffs/CURRENT_CONTEXT.md).
> The owner renewed backend work after the stopped checkpoint. The rejected UI
> and dropped ChatGPT streaming roadmap remain out of scope. Backend lifecycle and
> optional UI/data source are reviewed, default-disabled and not deployed; see
> the dated continuation for fresh results and remaining acceptance gates.
> Read alongside `AGENTS.md`, `CONTRIBUTING.md`, and the actual working checkout.
> Detailed handover: `docs/handoffs/NODUS_HERDR_AGENT_HUB_MASTER_PROMPT.md`.

## North star

**Owner correction, November 9: Nodus is the unified workspace for Hermes, Claude,
Codex and CLI terminals across devices.** It should replace switching between
separate monitoring interfaces, with conversations and supported responses in Nodus.
**Herdr is one main integration, not the source of truth or required parent of
every tool.** Herdr supplies persistent sessions and agent-to-agent facilities
where used. Other tools may be connected independently through supported adapters.

The owner starts work on Linux, continues the **same Debian-hosted** session from Windows via a Herdr client over SSH, and monitors it from the Nodus browser/mobile interface. Windows should not need to run the server-side agents or expensive models.

Reuse each tool's supported runtime and collaboration interfaces. A unified
Nodus interface does not authorize a raw socket proxy, terminal-text scraping,
duplicate inference sessions, or invented access to arbitrary desktop chats.
The existing reviewed adapter supplies Herdr metadata only; the broader workspace
is the product target, not a claim that all conversation connectors are built.

## Current project is working — protect it

GitHub project: `Lanciouss/nodus`. The deployed/working checkout may be newer than the public-facing documentation on `main`; inspect the **actual checkout, status, branch, and installed services** before edits. Existing Nodus functionality must remain intact: machine map, power/wake/shutdown flows, scheduling, SSH terminal gateway, owner authentication, device pairing, notifications/ntfy, appearance and animations, Tailscale private HTTPS, installers, and recovery/rollback.

The repository's previous release documentation describes Expo 57 / React Native Web / Expo Router and a Python controller + terminal gateway. Check versions in the target working tree; do not assume old release files describe the active deployment. Follow `AGENTS.md` Expo-version instructions.

**No unsolicited rewrites, destructive migrations, automatic machine shutdowns, or changing production Tailscale routes.** Additive, optional, reversible modules only. Keep the original core functional if the Agent Hub or Herdr is absent.

The old ChatGPT browser-streaming idea has been dropped from the future roadmap. Do not build more of it. **Do not delete an existing, working installation or feature without explicit owner approval.**

## Deployment and roles (decided)

- Primary coordinator and agent runtime run on the owner's **headless Debian server** for the initial release (combined-host topology).
- Nodus stays browser-first, with private Tailscale access initially. Its current device-control infrastructure remains authoritative.
- Herdr Desktop / herdr-core is one supported integration target; distinguish it from the older separate Herdr TUI backend. It is not authoritative for independent Hermes, Claude or Codex conversations.
- Windows/Linux desktop Herdr clients may connect to the same server-side core over SSH. Client disconnection should not stop running terminal processes; host reboot **does** interrupt running agents.
- Nodus adds an **Agent Hub** near the bottom of existing navigation (above Settings where suitable), preserving established design patterns.
- Initial integration targets: Herdr, Hermes, Claude and Codex, alongside existing SSH terminals. Detect activity where supported, but ask per tool/device before recording messages or images. No extra provider subscription is implied.
- Cross-machine worker distribution, optional OS-specific agent/tray installers, optional API connectors, and hosted/cloud deployment are future extensions. Do not make them prerequisites.

## Verified Hermes provider baseline

Existing successful Hermes + AgentRouter config used modern top-level `providers.agentrouter`, not a legacy custom provider:

```yaml
providers:
  agentrouter:
    base_url: https://agentrouter.org/v1
    key_env: AGENTROUTER_API_KEY
    transport: codex_responses
model:
  provider: agentrouter
  default: gpt-6-astra
```

Actual API key belongs only in `~/.hermes/.env` as `AGENTROUTER_API_KEY`. Never copy, print, commit, or send that key into Nodus browser state, logs, messages, screenshots, or prompts. Don't revert to `co.agentrouter.org`, `chat_completions`, `custom:agentrouter`, or stale `model.base_url`/`model.api_mode`; those previously failed. Preserve the installed instance; validate a separate Debian instance before migrating anything.

## Herdr facts and trust boundary

Current Herdr docs: https://github.com/herdrdev/herdr-core and https://herdr.dev/core/ .
- `hc` supports persistent terminals, `hc run`, `hc send`, helpers, `hc wait`, remote machines via SSH, `hc events`, and a versioned OpenRPC schema from `hc schema`. Verify the **installed version** and its actual schema before coding adapters.
- The Program Status Protocol (OSC 7501) can report states. If an agent does not emit status, display **Unknown**; do not infer success/approval from scraping terminal text.
- `herdr-core` is **not a sandbox**. Its socket allows command execution with the account that runs it, with no separate per-client auth. Never proxy its raw socket/API to browsers or expose it publicly. Keep it isolated under a non-root, least-privilege service identity; authorize all Nodus operations through a narrow adapter. No unrestricted arbitrary-command endpoint.
- Herdr terminal contents, saved screens, profiles, and logs may contain secrets. Prefer metadata-only reads. Do not capture transcripts by default.
- A viewer disconnect does not end a running process; a machine reboot interrupts it. Restoring a terminal layout is not the same as automatically resuming a lost AI task.

## Agent Hub scope (first release)

Latest November 9 UI decision supersedes the earlier four-tab restriction: add
a global **AI** tab above Settings, with device selection and conversations,
attention and tool connections. Keep the existing selected-device **AI stats**
action, anchored card and topology. Simplify its summary to one line. The optional web build uses
`EXPO_PUBLIC_AGENT_HUB=1`, default off. Origin-bound owner sessions authorize
metadata; never compare local profile or managed-target IDs to API identity.
Unlinked laptops must not inherit the controller's agent statistics.

The owner requested questions/images, allowlisted low-risk auto-confirm and
review-first prompt scheduling. These conversation/action capabilities are not
provided by the reviewed metadata adapter. Source UI states this explicitly;
bounded browser-local reminders store review text only and send nothing. Never
claim usage-reset detection, background delivery or automatic continuation from
these reminders. See `docs/agent-hub-ui.md` for limits and the next connector gate.

Read-only source currently reports Herdr connection state, bounded generic session
statuses/process lifecycle and recent safe event summaries. Agent identity,
project, chats and usage remain unavailable. Show stale/offline clearly.

Nodus owns the combined interface, not a fabricated universal conversation store.
Retain source/device/session provenance. Herdr-native delegation remains available
through Herdr's supported boundary; other connectors do not have to pass through
Herdr. Detection never implies recording permission or authority to approve.
See `docs/handoffs/UNIFIED_AI_WORKSPACE_2026-11-09.md` for the updated contract.

## Cost, tokens, and performance

- Agent-to-agent messages should be **task-driven, bounded, and reference-based**, not constant unproductive chatter. Pass objective, scope, relevant file/commit references, acceptance criteria, output location, and concise decision summaries.
- Prefer deterministic scheduling; no mandatory extra planner model, giant transcript replay, vector DB, Kubernetes, or second orchestration stack.
- Run inference only when tasks require it. Budget turns, token usage, concurrency, and external API spend; count provider usage only when reported.
- Keep Nodus and Herdr adapter tiny at idle: lazy UI, event-driven or bounded polling, capped event retention, bounded output, isolated CPU/RAM, and no duplicate browser-streaming requirement.
- Protect existing device-control services from resource starvation. Record baseline and post-integration RAM/CPU/network measurements on real hardware; do not invent performance claims.

## Security / safety / recoverability

Tailscale private access + Nodus authenticated owner sessions. Per-operation authorization; deny-by-default for starts/stops/sends/approvals and device controls. Do not let an AI runtime inherit power-controller SSH keys, root services, or host Docker socket. Separate Herdr execution service account(s) from privileged Nodus controller. Protect local filesystem and Git working trees. Do not auto-merge/deploy; require explicit owner approval for high-impact actions. Never run unattended real shutdown/wake tests.

Configuration-only Nodus backups; Herdr session state/credentials excluded unless explicitly opted in. All changes must be additive, feature-flagged, testable in isolated fixtures, and reversible with clear rollback. Failure or absence of Herdr must never break Nodus power controls.

## Agent working method

1. Read this file, `AGENTS.md`, `CONTRIBUTING.md`, then inspect **current branch, dirty files, relevant APIs, tests, and deployed services**. Assume agents may be working concurrently; never overwrite their edits.
2. Consult `docs/handoffs/NODUS_HERDR_AGENT_HUB_MASTER_PROMPT.md` for deliverables and acceptance checks.
3. Verify installed Herdr version and schema **inside disposable isolation**. `hc schema` in 0.1.18 autostarts the selected core and may recover kept shells; it is not safe offline introspection against the host default session. Check actual events, remote attach and provider rules without guessing interfaces.
4. Audit risks; implement smallest additive increment behind a feature flag in a dedicated branch/worktree, with isolated mocks and rollback.
5. Run existing and new regression tests. Do not run physical power commands.
6. Report changed files, test evidence, benchmark results, known limitations, and exact safe deployment steps.

## Verified isolated proof — not deployed

- See `docs/handoffs/NODUS_HERDR_PHASE0_1_AUDIT.md` and
  `spikes/001-herdr-readonly/README.md` for reproducible evidence and open gates.
- The disposable non-root proof validates hc 0.1.18 / protocol generation 1,
  explicit OSC status, native fixture child messaging/wait, and same-program
  continuity across a local viewer disconnect/core restart. It does **not**
  establish Windows client or host-reboot continuity, or real AI cooperation.
- The bounded read-only projection is default-disabled and has no Nodus runtime
  imports, owner-auth endpoint, UI, notification bridge or service installation.
  Missing-core reads do not autostart Herdr. Do not deploy the spike directly.
- Installed Codex rejects hc's documented `--no-daemon`; the active Hermes model
  differs from the handover. Neither provider configuration was changed.
  Keep compatibility testing isolated. See
  `docs/handoffs/NODUS_HERDR_AGENT_TEST_RESULTS.md` for attempted agent tests and
  verified bounded diagnostics. An isolated Hermes/Astra response and deterministic
  Herdr parent relay are now proven; native status and broader AI cooperation
  remain unverified. Additional credentialed inference needs owner approval.

## Maintain this context

Keep it short, high signal, and updated only when an architecture decision is actually confirmed or a tested capability is proven. Distinguish **implemented / verified** from **planned**. An agent must be explicitly told to read this file or have project-instruction loading configured; a Markdown file does not magically become model memory. Never include secrets.
