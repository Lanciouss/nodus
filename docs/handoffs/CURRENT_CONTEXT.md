# Nodus — current project context and resume point

> **Current direction, November 21, 2026.** [Power Control redesign proposal](POWER_CONTROL_REDESIGN_2026-11-21.md).
> The owner redirected the product toward computer power management. Pause AI
> and orchestration work. The prototype is ready for design review before any
> client or controller changes. Earlier checkpoints below are historical.

> **Current: [orchestrator Step 2 research](ORCHESTRATOR_STEP2_RESEARCH_2026-11-10.md).**
> Owner confirmed research; hybrid is recommended, not yet approved to build.
> No orchestration code or live calls. Wait for explicit Step 3 approval.
> Previous [minimal AI UI/public snapshot work](AI_MINIMAL_CHAT_2026-11-10.md)
> is preserved separately; overlay foundation is unused WIP with open findings.
> Keep the current repo private. Clean snapshot preparation is approved, while
> old personal Git metadata, licensing and final snapshot checks remain gates.

> **Latest frontend increment: [supported AI flows](AI_SUPPORTED_FLOWS_2026-11-09.md).**
> The owner approved integration into the existing built Nodus shell. Activity,
> configured Hermes checks/future permission and controller-backed manual reviews
> are implemented and independently reviewed, with 94 frontend tests and scoped
> browser/real-HTTP fixture checks. Both feature exports, TypeScript, lint and
> 73 focused backend tests passed. Source branch `work/ai-supported-flows-2026-11-09`.
> No live conversation/capture/execution connector or production deployment.
> This supersedes frontend-waiting statements below; the rejected redesigns
> remain rejected. Preserve the existing build-11 phone shell and other features.
> Source `cb318f2a318f7822fd6258e239193a9e1c77f0af`, all 26 changed blobs
> remotely verified. CI run 42645481674 passed backend and both frontend jobs.

> **Backend coordinator complete; frontend has a separate agent.**
> Ready-to-stop handoff: [backend verification](BACKEND_FOCUS_2026-11-09.md) and
> [frontend integration contract](FRONTEND_BACKEND_CONTRACT_2026-11-09.md).
> Consent, queue and rollback findings have accepted independent closure.
> Accepted source: `371015ec745a82d95dfde2b00bc9f661b49cc761`, published and
> remotely read back on `work/ai-connections-2026-11-09`. 234 backend tests,
> 48 installer/package tests and 19 extracted-package HTTP checks passed.
> Frontend integration can proceed only for the supported contract; live
> conversation adapters, capture and execution remain unavailable.
> Existing local UI drafts are frozen and the installed app is unchanged.

> **Latest owner correction: preserve the existing built app.**
> [Verified existing UI and phone baseline](UI_BASELINE_2026-11-09.md).
> The owner rejected the shown AI connection-controls presentation. Inspect the
> README's populated mobile captures and the deployed navigation-motion branch;
> the existing phone shell is build 11, not the build 10 mistakenly rebuilt.
> UI drafts remain unapproved/unmerged; source test passes do not change that.
> This supersedes the older mockup direction below.

> **Earlier UI direction:** the owner rejected the just-built stacked AI layout
> and requested an Astryx-based mockup before further implementation. See
> [the design draft and verified reference](../prototypes/astryx-ai/README.md).
> Only the prototype/context changed. Earlier source-test acceptance is not UI
> design approval and does not authorize deploying the rejected presentation.

> **Latest owner clarification and active work:**
> [Unified AI workspace](UNIFIED_AI_WORKSPACE_2026-11-09.md).
> Nodus unifies Hermes, Claude, Codex and CLI terminal monitoring/conversations.
> Herdr is one integration, **not** the source of truth. Add a global AI tab;
> detect tools separately and ask per tool/device before message/image recording.
> This supersedes older four-tab and Herdr-primary product restrictions below.
> Current conversation/detection connector gaps remain explicit, not enabled.
>
> **Latest progress: [Implementation, 2026-11-09](IMPLEMENTATION_PROGRESS_2026-11-09.md).**
> The owner directed work to completion and explicitly authorized additive UI.
> Lifecycle and optional UI/data source are implemented and independently reviewed;
> 161 backend and 71 frontend tests pass. Backend Python 3.12 CI is green. The UI
> stays inside the selected-device card, with desktop popup/account fixes. No
> Agent Hub production deployment or agent conversation capability is enabled.
> Full recovery background: [Codex continuation](CONTINUATION_2026-11-08_CODEX.md).
>
> **Earlier checkpoint below:** its lifecycle-stub/UI-approval statements are historical.
>
> **Previous resume point: [Codex continuation, 2026-11-08](CONTINUATION_2026-11-08_CODEX.md).**
> The owner renewed backend source work. Newer checkpoint `91564a4` was recovered
> without overwriting other worktrees. Machine-readable contracts and the isolated
> real-core component runner now pass; the inherited lifecycle stub still fails.
> Backend remains WIP, default-disabled and not deployed. No UI redesign is approved.
> Follow the linked report for fresh tests, source locations and exact next steps.
>
> **Historical checkpoint below:** retained unchanged for recovery. Pending review
> and component-test statements below describe its earlier capture, not today's
> complete state. Do not apply its older recovery patch over the newer candidate.

**Checkpoint: 2026-11-08. This is a context/backup branch, not a release.**

Read this first, then [NODUS_AGENT_CONTEXT.md](../../NODUS_AGENT_CONTEXT.md),
[AGENTS.md](../../AGENTS.md), [CONTRIBUTING.md](../../CONTRIBUTING.md), and the
[master handover](NODUS_HERDR_AGENT_HUB_MASTER_PROMPT.md). This checkpoint's later
verified facts and owner decisions supersede historical status statements in
older reports; those reports are retained as evidence, not silently rewritten.

## 1. What the owner currently wants

- Preserve the existing working Nodus application. Inspect what is already built
  before proposing changes. Existing device map, controls, terminals, schedules,
  accounts/workspaces, themes, animations and notifications are not disposable.
- The owner authorized backend work while reviewing screen/navigation proposals.
  Backend authorization is separate from UI approval or deployment permission.
- **The proposed redesign was explicitly rejected: do not build, merge or deploy
  it.** Its UI worker was stopped. No replacement design is approved.
- Inspect the real selected deployment at desktop/mobile widths and representative
  populated views before any future proposal. The browser available to this
  review reached an **unpaired welcome screen**, not the private populated map.
  Reusing colors alone does not preserve the owner's built interface.
- The latest request is to preserve as much project context as possible on GitHub.
  This does not authorize production deployment, account/credential changes,
  additional paid inference, a UI restart, or merging into `main`.

## 2. Product and architecture boundaries

Nodus remains the lightweight browser-first device dashboard and secondary agent
monitor. Herdr desktop is the primary operations UI; Debian-hosted Herdr Core owns
persistent programs. Windows/Linux clients should eventually reconnect to those
same server-side sessions rather than duplicate them. Windows continuity is not
verified. A core restart test is not a host-reboot or AI-task-resumption test.

Herdr's socket has full same-account authority, not per-client read-only auth.
Do not expose it to browsers, proxy arbitrary commands, or give a collector the
controller's root/power keys, Docker socket, SSH credentials or unrelated secrets.
Use an independently approved least-privilege identity and a narrow metadata-only
boundary. Unsupported/native-unreported status is **Unknown**, not inferred from
screen text or process exit. No duplicate orchestration/message-bus stack.

## 3. Working application versus development branches

| Location / revision | Meaning |
|---|---|
| `main`, `5cec2dc0ccef27cf7886af652e841beb1063c0a0` | Clean original checkout; actual application source baseline |
| `spike/herdr-audit`, `af311d4` | Five local commits of reviewed experimental code, tests and evidence; inherited by this context branch |
| `docs/context-handoff-2026-11-08` | This branch: reviewed spike history plus consolidated context and explicitly unreviewed backup patch |
| `feature/agent-hub-backend` | Separate local, uncommitted backend draft; independent review fixes underway/not finally accepted at capture |
| `feature/agent-hub-ui` | Rejected/stopped isolated UI draft; **not included or authorized for merge** |

Audited local roots are `/home/your-user/hermes-workspace/nodus`,
`nodus-herdr-spike`, `nodus-agent-hub`, `nodus-agent-hub-ui`, and
`nodus-context-handoff`. These local paths are recovery hints, not portable
installation defaults. Do not assume a similarly named remote branch exists.

The old scratch `nodus-projection` worktree only held an identical projection
and older tests; it was not another hidden production backend.

### Deployed state rechecked during this review

- Selected web assets: **1.1.3-motion.1**. Release docs/workflow say **1.1.2**;
  package metadata says **1.0.0**. Do not replace newer selected assets merely by
  rebuilding older release documentation.
- API/gateway health: both HTTP 200 with `{"apiVersion":1}` on loopback
  8766/8767. This is liveness, not a physical power or phone-acceptance test.
- API PID **1120**, gateway PID **1121**, active since 2026-11-08 06:30:35 PST.
  Historical evidence's PIDs 1182/1183 are from the prior run.
- Installed API, owner-account, HTTP-security, legacy bridge and terminal-gateway
  Python files hash-match the untouched original checkout.
- Full installed web asset-manifest equivalence remains unverified because the
  normal account cannot read that release directory.
- No production restart, source deployment, power test or Tailscale route change
  was performed by the backend/review work.

## 4. Implementation and acceptance status

| Area | Evidence / status |
|---|---|
| Existing Nodus private beta | Fresh original baseline: 63 Node + 85 backend + 7 installer tests, TypeScript; services healthy |
| Audit and isolated core proof | Implemented experimentally; reviewed source and historical real-core evidence included |
| Actual Hermes/Astra response | Latest approved historical attempt passed and wrapper relayed response to parent |
| Actual Codex response | Latest historical attempt explicitly failed because workspace credits were exhausted |
| Autonomous AI delegation / native statuses | Not proved; neither tested agent emitted native PSP state |
| Owner-only read-only backend | Draft implemented and tested; three independently reproduced review defects require accepted fixes |
| Agent Hub UI | Rejected proposal stopped; no approved production screen/navigation implementation |
| Private activity feed | Included in backend draft, bounded owner-only polling; not external notifications |
| Start/send/stop/approve controls | Unsupported, capability flags false, intentionally no mutation routes |
| Dedicated identity/service deployment | Not executed; current operator has supplementary access and is unsuitable |
| Windows/phone, performance soak, production rollback | Separate unexecuted acceptance gates |

The historical inference allowance is spent. Do not treat a successful catalog
GET, expired authorization, or a failed prior request as permission for another
credentialed run. Cost/token usage was not reported; do not invent it.

## 5. Backend contract and implementation

Read [the API contract](../agent-hub-api.md),
[implementation/TDD/setup/rollback handoff](AGENT_HUB_BACKEND_IMPLEMENTATION.md),
and [parent verification/review findings](AGENT_HUB_PARENT_VERIFICATION.md).

- `backend/agent_hub.py`: root-side strictly protected bounded snapshot reader;
  does not import the collector or access the core socket.
- `backend/agent_hub_worker.py`: separate optional non-root collector; fixed RPC,
  reconnect/resnapshot, safe projection, atomic publication, singleton lock.
- `backend/herdr_readonly.py`: reviewed transport/projection with long-idle policy;
  compatibility pinned to **hc 0.1.18 / protocol generation 1**.
- `backend/api.py`: additive owner-only `GET /v1/agent-hub` and
  `GET /v1/agent-hub/events`; legacy pairings rejected. Reauthorize after I/O.
- Default OFF: no worker, core socket or configuration lookup from an absent API
  setting. Missing/broken optional integration must not break device controls.
- Limits: 64 sessions, 32 activity records, 65,536-byte snapshot, 4,096-byte config;
  opaque IDs, generic labels, no argv/cwd/title/transcripts in returned metadata.
- Cursor/generation reset across reconnect or missed snapshots; stale/offline are
  distinct. Coalescing can defer a lone update until the next core heartbeat;
  overview polling need not display every intermediate state. Retained activity
  must preserve bounded accepted transitions.
- Existing notifications are not safely owner-audienced by default. No private
  Herdr details have been wired into their shared/external delivery path.

### Known review defects at checkpoint

1. **Staleness after lock contention:** age was computed before waiting for final
   controller authorization, allowing an over-threshold snapshot to look fresh.
   Read outside the lock; reauthorize then calculate freshness from that same
   snapshot immediately before sending. Test both endpoints.
2. **Malformed URL error/log path:** logging or unsupported-method parsing can
   throw on malformed absolute targets and suppress the intended 400 response.
   Sanitize generically, preserve response/slot cleanup, and test disabled mode.
3. **Signal deadlock:** `Event.set()` inside SIGTERM/SIGINT can reacquire the
   non-reentrant lock already held by `Event.wait()`. Use a lock-free handler and
   a deterministic actual-signal regression with bounded subprocess cleanup.

API and worker fixes were delegated to separate file owners. **Do not mark these
closed from source appearance or a subagent summary.** Require failed-before /
passed-after tests, parent reruns and independent re-review. Final acceptance was
not available when this archive was prepared.

## 6. What is backed up here

- Original master specification and concise project memory.
- Full committed audit/spike history, both experiment directories, safe evidence
  JSON and previous independent reviews. These experiments are not deployed.
- Backend contract, implementation/TDD report, setup/rollback instructions and
  independent findings with verified pre-fix regression results.
- [Recoverable backend source/test patch](checkpoints/agent-hub-backend.patch) and
  [capture manifest/hashes](checkpoints/agent-hub-backend.json). **Unreviewed WIP**;
  the patch is not applied to runtime files on this context branch. It may contain
  in-progress fixes/tests. Original 135-test results do not certify this snapshot.
- [Checkpoint recovery and verification notes](checkpoints/README.md).

Excluded: credentials, `.env`/auth stores, private terminal transcripts/screens,
raw chat/delegation transcripts, private phone/contact data, installed runtime
state, rejected UI code/mockups, and unverifiable claims of production success.

## 7. Verified checks and environment pitfalls

Parent reruns before fixes: backend **135** passed (41.347s), Node **63** passed
(4861.72679ms), TypeScript exit 0, installer fixtures **7** passed (0.149s), optional
systemd unit offline validation exit 0. Original backend baseline was 85; new
transport/boundary/worker tests account for the increase. These are overlapping
suites, not disjoint totals to add together.

Use `umask 0022`: group-writable fixtures under 0002 are correctly rejected.
Use a compatible Python with pinned aiohttp (the audited read-only gateway venv
worked with `PYTHONDONTWRITEBYTECODE=1`); system Python lacks aiohttp. Existing
AppKey/deprecation warnings were observed. No live environment was repaired for
tests. New worktrees lacked Node dependencies: identical lockfiles were verified
before a temporary worktree-only symlink, then the link was removed.

The new real-core backend probe correctly failed the production identity guard:
unprivileged user namespaces expose unmapped supplementary groups as overflow
IDs. Do not weaken that check. A direct collector component proof is not a
production worker CLI/service proof. Its initial overview-status assertion also
contradicted documented coalescing; the corrected activity-based probe still
needs an accepted complete rerun. Earlier real-core proofs do not replace it.

## 8. Next engineer's first steps

1. Inspect current Git/worktree state and any still-running editors; do not
   overwrite the active backend worktree with this older patch.
2. If recovering elsewhere, use the checkpoint instructions in a fresh worktree,
   validate hashes and applicability, then inspect all three review fixes.
3. Run focused regressions, complete backend suite, strict resource-warning
   boundary tests, Node/TypeScript, installer fixtures and offline unit validation.
   Keep TDD and independent review; no production smoke/power/provider calls.
4. Complete the isolated real-core component probe and clearly retain the separate
   dedicated-account CLI/service gate. Record real results, including failures.
5. Only after accepted fixes, commit the backend separately and refresh handoffs.
   GitHub archival approval is not permission to merge/deploy.
6. For UI work, first inspect the owner's actual populated existing interface,
   present an additive proposal separately, and obtain explicit visible approval.
7. Production identity/provisioning, resource/rollback measurements, Windows
   continuity, any further inference and external notifications need separate
   permission and acceptance evidence.
