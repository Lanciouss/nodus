# Codex continuation — Nodus Agent Hub

**2026-11-08, Asia/Manila. Backend WIP; not a release or deployment approval.**

This is the latest resume point for this branch. It supersedes old pending/freshness
statements only for the precise checks below. Preserve the historical reports.
The owner asked this engineer to read the other agent's context, report progress,
start the assigned work, and save everything another engineer needs before usage
runs out. The owner explicitly renewed source work after the earlier stopped
checkpoint; that renewal does not authorize production changes or rejected UI.

## Product decisions and authorization

- Preserve the working Nodus UI: device map, power/wake confirmations, schedules,
  SSH terminals, accounts/controller profiles, synchronized settings, five themes,
  animations, logo-only launch and notifications/ntfy.
- The former ChatGPT browser-streaming roadmap is dropped. Do not continue the
  old streaming installer/runtime work. Do not delete retained private profiles
  or any working installation without separate approval.
- The proposed Agent Hub redesign was rejected. No replacement UI is approved.
  Inspect the real populated existing app at mobile and desktop widths, then
  present an additive proposal and get explicit approval before frontend edits.
- Herdr Desktop is the operational UI. Debian-hosted Herdr Core owns persistent
  programs. Nodus adds secondary metadata monitoring, not another orchestrator.
  Future Windows/Linux clients must connect to the same Debian sessions; that
  continuity is not yet verified. Reboot interrupts running agents.
- Start with owner-only, read-only, optional/default-disabled Agent Hub. No raw
  core/socket proxy, terminal scraping, arbitrary commands, or start/send/stop/
  approve routes. Unsupported/unreported state is Unknown, never inferred idle.
- No production service restart/install, provisioning, Tailscale/Funnel changes,
  account/provider configuration changes, real power operations, merging to main,
  release activation or further credentialed inference is authorized here.
- The previous inference allowance was spent. Hermes/Astra's historical response
  is real; Codex's historical credit failure is real. Neither establishes native
  agent status or autonomous cooperation. No provider call was made this turn.
- Update and push sanitized context before a milestone or approaching a usage
  limit. Include actual failures and the precise next step; never raw chats,
  terminal screens, auth stores, pairing codes, provider keys or private state.

## Source locations and chronology — avoid stale checkouts

### Verified GitHub state at resumption

- Repository: `Lanciouss/nodus`.
- Main: `5cec2dc0ccef27cf7886af652e841beb1063c0a0`; application source is the
  original 1.1.2 baseline plus November 7 context documentation.
- Prior context branch `docs/context-handoff-2026-11-08`:
  `697c0c4766765df3a4cdffbb4716118141c26f48`. Contains experiments, safe evidence,
  and an unreviewed non-applied backend recovery patch. It was not the newest
  local backend source.
- Three old native/navigation PRs remain open and unmerged: #1 fullscreen,
  #2 navigation motion, #3 isolated ChatGPT viewer. PR #3 belongs to the dropped
  roadmap; do not merge it as part of Herdr work. Main is not the selected live
  web release. No PR merge/release was performed in this turn.

### Newer checkpoint found on DebianServer

Read-only SSH inspection found `/home/your-user/hermes-workspace/nodus-backend-ready`,
branch `wip/agent-hub-backend-20261108`, clean at
`91564a4d53cfeabebeb218e345e3f7e59f283f4d`.
Its parent `d7b4967` records prototype revalidation and the schema-autostart incident.
`STOPPED_BACKEND_WIP.md` explicitly labels incomplete artifacts. This was newer
than the recovery patch on GitHub, so the old patch was NOT applied over it.

Other Debian worktrees were preserved:

- `nodus`: clean main at `5cec2dc`.
- `nodus-agent-hub`: original dirty backend draft based on main.
- `nodus-backend-contract` and `nodus-backend-lifecycle`: interrupted dirty drafts
  based on `d7b4967`; do not overwrite or stage their files.
- `nodus-agent-hub-ui`: rejected UI draft; leave it out of implementation.
- `nodus-herdr-revalidation`, `nodus-herdr-spike`, `nodus-context-handoff`:
  audit/history/context worktrees.

### Current writable review checkout

On the Arch development laptop:
`/home/your-user/Projects/nodus-agent-hub-review-2026-11-08`,
branch `review/agent-hub-2026-11-08`, cloned read-only over SSH from the clean
Debian checkpoint. No other agent's checkout was edited. Current commits on this
branch preserve the checkpoint plus the changes below. The GitHub publication
uses the prior verified context branch as its parent and preserves historical
archive files; local checkpoint history and publication SHAs may differ.

Two older Arch checkouts are unrelated to the current writable branch:
`/home/your-user/Projects/power-control` is an extensively dirty historical UI tree;
`/home/your-user/Projects/nodus-v1a-2026-11-01` contains unfinished, uncommitted
ChatGPT-streaming work. Preserve both. Do not resume, reset, clean or promote
either to satisfy the Herdr task. Existing dependencies were read-only reused
from power-control only after matching lockfile hashes.

## Live application — read-only recheck this turn

- Selected `/release.json`: **1.1.3-motion.1**.
- API loopback 8766 and gateway 8767: HTTP 200, `{"apiVersion":1}`.
- `power-control-api.service`: active, PID 1120.
- `power-control-terminal.service`: active, PID 1121.
- Both service start timestamps remained November 8 06:30:35 Manila time after
  source work; no restart/deployment happened here.
- Earlier independent evidence hash-matched installed Python to untouched main.
  This turn checked health/version/PIDs, not full installed-web manifest equality.
- App liveness does not prove real power behavior, phone acceptance or UI parity.
- Existing iPhone build 11 fullscreen fix was owner-verified in the earlier chat.
  The new Herdr feature is neither installed on the phone nor deployed on Debian.

## Backend structure and boundaries

- `backend/api.py`: additive GET `/v1/agent-hub` and `/v1/agent-hub/events`;
  require an unexpired owner session, reject legacy pairing, reauthorize after
  protected-file I/O. Original gateway proxies bounded JSON; no SSE was added.
- `backend/agent_hub.py`: root-side protected snapshot reader, strict schema,
  freshness/count/cursor projection. It does not import collector/core transport.
- `backend/agent_hub_worker.py`: optional non-root collector, exclusive lock,
  fixed subscription, bounded projection, coalesced atomic file publication,
  retry and clean signal shutdown. Default invocation does not start collection.
- `backend/herdr_readonly.py`: allowlisted transport/projection pinned to reviewed
  **hc 0.1.18 / protocol generation 1**, not an arbitrary RPC endpoint.
- Worker identity rejects root and supplementary access. The actual operator has
  supplementary groups and is not a suitable production identity. Do not weaken
  the guard to get tests/service startup to pass.
- Herdr Core is not a sandbox. Same-user socket access gives command authority;
  the worker's fixed calls are an application policy, not per-client Core auth.
  Keep power keys, Docker socket, provider credentials and owner sessions apart.
- Bounds: 64 sessions, 32 activity records, 65,536-byte snapshot, 4,096-byte config,
  fixed safe labels/opaque IDs; no title, cwd, argv, transcript or agent inference.
- Finished process does not imply task success. Explicit PSP done is still a
  reported status, not independently verified success. Overview can coalesce
  intermediate changes; retained activity must preserve accepted transitions.
- No private agent events enter shared notifications/ntfy. External delivery needs
  a separate reviewed owner-audience/expiry boundary.

## Work completed in this continuation

### Machine-readable contract and future UI handoff

Added `docs/api/generate_agent_hub_contract.py` and generated schema, OpenAPI and
14-case synthetic fixture files. The fixtures use the real metadata projection at
a frozen clock with synthetic IDs; no socket, provider or production-state access.
Strict DTO object fields reject extra metadata; mutation capabilities are false.
Host-label constraints match the actual API configuration validator. Runtime
checks remain authoritative for counts, ordering, input types and freshness.

Added `docs/handoffs/AGENT_HUB_UI_CONTRACT.md` with honest state/count semantics,
poll cleanup/account-switch rules, reset/deduplication, all unsupported features
and the explicit UI approval gate. No frontend code changed.

### Completed isolated real-core component runner

The inherited `tests/herdr_backend/run.py` pointed to a missing `probe.py`.
Added the guarded probe. It reuses the reviewed bubblewrap launcher with fresh
HOME/XDG/state/socket, no network routes/host home/credentials and read-only backend.
CLI operations exist only inside this credential-free test namespace. Bounded
temporary CLI output avoids unrestricted buffered replies. The production adapter
gains no execution methods.

Fresh result: one test passed in **10.095s**, hc 0.1.18. Real core -> Collector
component -> protected file -> owner HTTP passed. Activity retained working,
blocked and done; unreported status stayed unknown. Legacy was 403; original
device route stayed 200. Collector SIGTERM exited 0, published offline and
retained inventory. Scratch core stop was confirmed. Safe evidence:
`evidence/codex-resume-20261108/real-core-component.json`.

**Scope limit:** this intentionally tests the Collector component, not the guarded
production CLI/service. The sandbox caller was rejected by the production identity
check; the guard was preserved. No dedicated account/service startup, Windows,
phone, host reboot, AI cooperation or resource soak is proved by this test.

### Review fixes carried by the checkpoint

Fresh targeted tests pass for freshness after final authorization lock, malformed
target sanitization/log cleanup (including bracketed invalid POST targets), and
actual SIGTERM/SIGINT interrupting worker waits. No runtime fix was newly made
here; these were already in checkpoint 91564a4. Historical failed-before/reviewer
evidence remains in `history/backend-draft/`. Do not claim a new independent
review accepted the whole candidate: independent final re-review remains pending.

## Exact verification and limitations

Development environment: Arch kernel 7.2.11-arch1-1, Python 3.11.16 from the
existing `/opt/hermes-agent/venv/bin/python`, aiohttp **3.14.3**, jsonschema **4.26.0**,
Node **24.21.0**. No software/dependency was installed. This differs from Debian's
historical Python 3.13.5/aiohttp 3.14.5 and CI Python 3.12; do not claim parity.

Use `umask 0022`, `PYTHONDONTWRITEBYTECODE=1`, and a private TMPDIR under HOME.
An initial attempt used public `/tmp`, whose mode 1777 correctly failed the strict
path ancestry checks; it produced 22 failures and 43 errors across subtests. No
security validation was weakened. Repeating in a private directory reduced this
to the one real unfinished lifecycle failure below.

| Check | Fresh result |
|---|---|
| Entire backend unittest discovery | **148 run, one failure** in inherited lifecycle stub; 44.659s. Not green. |
| `test_agent_hub_contract.py` | 3 pass, 0.301s (strict ResourceWarning run). Missing-schema RED observed before generation. |
| `test_agent_hub_http.py` | 12 pass, 6.737s, ResourceWarnings as errors. |
| `test_agent_hub_worker.py` | 12 pass, 8.071s, ResourceWarnings as errors. |
| Existing Node suite, serial | 63 pass, 0 fail/skipped, 3486.149ms. |
| TypeScript `--noEmit` | Exit 0, no diagnostics. |
| Original installer fixtures | 7 pass, 0.054s; fixtures only, not production install. |
| Backend package fixture | 1 pass, 0.047s; hashes/separation only. |
| Isolated-runner unit tests | 3 pass, 0.008s; not a host service test. |
| Real-core component runner | 1 pass, 10.095s, exact scope above. |
| Generated contract `--check` | Pass; no stale artifacts. |
| `systemd-analyze verify` optional worker template | Exit 0; did not start a unit. |

These suites overlap: do not add the numbers as disjoint tests. Existing gateway
AppKey/bare-handler deprecation warnings remain. Contract conformance uses already
installed jsonschema; release CI currently does not declare it. Approval/pinning
of new CI test tooling remains a gate, not an implicit dependency installation.

Reproduce from this checkout:

```sh
umask 0022
export PYTHONDONTWRITEBYTECODE=1
mkdir -p -m 700 "$HOME/.cache/nodus-review-20261108"
export TMPDIR="$HOME/.cache/nodus-review-20261108"
/opt/hermes-agent/venv/bin/python -m unittest discover -s backend -p 'test*.py'
/opt/hermes-agent/venv/bin/python -W error::ResourceWarning -m unittest discover -s backend -p 'test_agent_hub_http.py'
/opt/hermes-agent/venv/bin/python -W error::ResourceWarning -m unittest discover -s backend -p 'test_agent_hub_worker.py'
/opt/hermes-agent/venv/bin/python -m unittest discover -s backend -p 'test_agent_hub_contract.py'
/opt/hermes-agent/venv/bin/python docs/api/generate_agent_hub_contract.py --check
/opt/hermes-agent/venv/bin/python -m unittest discover -s tests -p 'test_release_install.py'
/opt/hermes-agent/venv/bin/python -m unittest discover -s tests -p 'test_agent_hub_package.py'
/opt/hermes-agent/venv/bin/python -m unittest discover -s tests -p 'test_herdr_backend_runner.py'
python3 tests/herdr_backend/run.py --bwrap /usr/bin/bwrap --hc "$HOME/.local/bin/herdr-core" --output "$TMPDIR/NEW-UNUSED-evidence.json"
```

Only supply reviewed installed binary paths. The launcher refuses root/existing
evidence. Do not run the inner probe directly or `hc schema` against host default
state. The prior audit accidentally autostarted the default core and recovered a
shell; the owner explicitly chose to leave those running. Never stop them as test
cleanup. Tests use only the separate scratch namespace.

Node dependencies were temporarily symlinked read-only from the old Arch project
after matching lockfiles (`d9f193d98b1595b28719eebc804068425d6246256d45b70554c12f246f8a2fca`).
The symlink was removed afterward. Use the documented Node 24 command and existing
compatible dependencies; no npm install was run. Raw test logs are local under
the private TMPDIR, not provider transcripts. Keep sanitized summaries/evidence
in Git rather than full logs.

## Next bounded task — lifecycle completion, not UI/deployment

1. Inspect the branch/dirty files and any newer other-agent edits first. Read this
   handoff plus `docs/AGENT_HANDOFF_POLICY.md`; inspect exact source, not just docs.
2. `backend/agent_hub_install.py:Lifecycle.run` is still a **stub** returning
   `applied:false`. `backend/test_agent_hub_install.py` fails the staged-install
   assertion. Do not pretend the installer works because bundle tests pass.
3. Fix the lifecycle fixture's baseline source first: it currently reads
   `HEAD:backend/api.py`, which is already the Hub-modified API in this checkpoint.
   Pin the true reviewed original API (`5cec2dc:backend/api.py`, SHA-256
   `3d03aadb98258d2ee623a2061f1102d698c819bbbe578a5e91ee93dd27a78041`).
   Do not broaden production hash acceptance merely to satisfy a drifting fixture.
4. Review the intended lifecycle contract before implementation: verified/pinned
   bounded bundle, file/path safety, separated root reader/non-root worker code,
   preserved original API and unrelated web/config/state, idempotent staged
   install/check/repair/disable/uninstall/rollback; no automatic API activation,
   Herdr mutation, route changes or credential handling. Start in disposable
   marked fixture roots, use failure injection and rollback before real apply.
5. Add negative tests for corrupt/tampered bundles, symlinks/hardlinks/unsafe
   ancestry, interrupted writes, conflicting installed code and repeated lifecycle
   operations. Keep default plan/check read-only and root application gated.
6. Rerun the full suite with private TMPDIR; require independent final security/
   logic review before accepting backend implementation. Earlier 143-test reports
   and today's targeted passes do not certify unfinished lifecycle files.
7. Approve/pin any missing development/CI dependency separately; no silent package
   installation. Keep backend source work on its feature branch; do not merge.
8. Update this resume point and the stable context, commit/push sanitized results,
   and read back the exact remote ref/files before stopping or usage exhaustion.

## Remaining release gates

Dedicated least-privilege execution identity/core provisioning; actual service
sandbox/limits; production optional install/repair/disable/uninstall/rollback;
controlled disabled/idle/active measurements and soak; approved additive UI;
Windows/Linux same-session attach; physical phone acceptance; provider-backed
agent cooperation/native status; safely owner-audienced external notifications.
None is implied by this checkpoint, schema generation or fixture success.

No live rollback is required for this continuation: no runtime files/settings
were changed. Never invoke the original controller installer merely to test this
branch; it restarts real services and does not package the optional Hub safely.
