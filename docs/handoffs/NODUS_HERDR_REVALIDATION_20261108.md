# Nodus–Herdr audit and isolated prototype revalidation

**2026-11-08 — Phase 0/1 checkpoint, not a release.**

## Verdict

The existing deterministic Herdr prototype was reused and freshly exercised rather
than replaced. All scoped regression, build and real-core tests passed. Independent
prototype review found no blocking defects. **Full Phase 1 remains PARTIAL:** real
Codex/Hermes cooperation, native agent status and cross-OS continuity are not proved
by these fixtures. No Agent Hub screen or production adapter was installed.

**Preservation exception:** running host `hc schema` unexpectedly autostarted the
default Herdr core and recovered a Bash shell. This is documented below, not counted
as a no-production-change pass. Nodus itself remained unchanged and healthy.

## Checkout and existing work

Read `AGENTS.md`, the exact Expo 57 reference, `NODUS_AGENT_CONTEXT.md`,
`CONTRIBUTING.md`, README, backend/terminal/release documentation, the master handover,
and the later context checkpoint in `nodus-context-handoff` before editing.

- Original `nodus/main`: clean, `5cec2dc0ccef27cf7886af652e841beb1063c0a0`.
- Existing reviewed spike: `spike/herdr-audit`, `af311d4`.
- New isolated worktree: `/home/your-user/hermes-workspace/nodus-herdr-revalidation`,
  branch `spike/herdr-revalidation-20261108`, based on `af311d4`.
- Existing backend, UI, context and projection worktrees were inspected and left
  intact. Their tracked and non-ignored untracked file hashes, HEADs and status
  matched before/after. Node dependency directories were not recursively hashed.
- The later context checkpoint records a rejected UI proposal and spent inference
  allowance. Neither was treated as fresh authorization. No backend draft was
  overwritten, accepted, merged or deployed by this pass.
- `gh` is unavailable and `git ls-remote origin` could not authenticate. Remote
  freshness and current CI results are **unverified**. No push was attempted.

This increment changes documentation and evidence only. It inherits the runnable
prototype and its existing tests; it does not introduce another implementation.

## Actual deployment and preservation

The selected web release is **1.1.3-motion.1**, not release documentation/workflow
version **1.1.2** or package metadata **1.0.0**. Never overwrite it with an older
rebuilt export on the strength of version labels alone. Its directory is not
readable by the normal account, so full installed-web asset equality is unverified.

Both loopback `/v1/health` endpoints returned HTTP 200 and `{"apiVersion":1}`.
API PID **1120**, gateway PID **1121**, and laptop bridge PID **1119** retained their
start ticks, unit membership and unit/drop-in hashes. Five installed Python files
(`api.py`, `owner_accounts.py`, `http_security.py`, `legacy_v4.py`,
`terminal_gateway.py`) remained byte-identical to original main.

Tailscale Serve configuration hash was unchanged: private 8443→8766 and
8444→8767, with unrelated routes retained and no AllowFunnel entries. No public
listener, installer invocation, production restart, device write, pairing operation,
notification send, or provider configuration change was performed. Installer-test
messages saying “Installed and healthy” concern **temporary fixtures only**.

Credential checks read permissions/ownership only, not contents. The operator's
sudo/docker supplementary groups make this account unsuitable as a least-privilege
production execution identity. Sandbox namespaces are not a substitute for that
future service-account review.

### Exception: `hc schema` autostarts

After the initial baseline, CLI documentation inspection included host `hc schema`.
This started default core PID **122386** and holder PID **122411**, and created the
0700 runtime directory. The preservation check detected the change. Host core
operations stopped immediately; no terminals were read or killed.

A fresh, network-isolated namespace per command reproduced:

| Installed hc 0.1.18 command | Creates core socket from empty state |
|---|---|
| `--version` | No |
| `--help` | No |
| `schema` | **Yes** |
| `--skill` | No |

The isolated schema stdout hash matched the earlier host schema output. Subsequent
**owner-approved metadata-only** inspection used a fixed direct socket connection
(no CLI autostart): one live Bash shell, terminal `t2`, PID **122419**, no reported
program status. No argv, cwd, transcript or job contents were retained. Recovery is
not proof of resumed AI work. The owner explicitly chose **“Leave the recovered
shell and core running.”** No stop was performed.

**Future audits must run `hc schema` only in disposable isolation.** Do not stop,
remove or restart the recovered host core to “clean up” without new authorization.
The no-host-change gate is qualified by this incident and owner-approved retained
state; the Nodus preservation checks still passed.

## Architecture audit and smallest next increment

The independent source audit confirmed these boundaries:

| Seam | Finding and consequence |
|---|---|
| `backend/api.py:137–147`; `owner_accounts.py:236–239` | Ordinary authentication accepts legacy pairings too. Agent Hub must explicitly require an unexpired owner session and reauthorize after snapshot I/O. |
| `power-control-api.service:7–12`; `legacy_v4.py:34–40` | Privileged controller loads power bridge. Never import the core-connected client into this service or grant it general Herdr shell authority. |
| `terminal_gateway.py:195–228` | Fixed upstream, selected headers, 30-second total timeout; not a ready-made SSE transport. Start with bounded same-origin JSON polling. |
| `terminal_gateway.py:156–189` | Existing SSH disconnect/expiry process cleanup must remain unchanged; it is separate from persistent Herdr ownership. |
| `api.py:238–255,295–359` | Notification storage/fan-out is shared; publisher eligibility does not enforce owner-session expiry. Private Herdr events cannot safely enter this path without audience/expiry tests. |
| Sidebar, bottom dock, motion-router order, page metadata and ProfileGate | Navigation has coordinated extension points; no UI work is approved by this checkpoint. |
| `scripts/package-release.py:13–22`; `release/install.py:17–23,242–251` | Packaging uses allowlists and existing activation restarts both services. Optional worker disable/rollback needs separate fixture-tested handling. |

Use the **existing uncommitted backend draft as a candidate**, not a parallel rewrite:
`backend/agent_hub.py`, `agent_hub_worker.py`, `herdr_readonly.py`, and small
`api.py` route changes. Its acceptance is outside this pass. The next bounded
increment is a default-off, owner-only overview from an atomic validated metadata
snapshot. Only a non-root collector accesses core. Root reads a bounded protected
file outside the authorization lock, reauthorizes, then computes freshness from
that same snapshot. Tests must cover disabled/no-I/O, legacy denial, expiry and
revocation races, malformed/stale snapshots and unaffected device routes.

Keep UI, SSE, external notifications, mutations, deployment and production identity
provisioning separate. The later context handoff's recorded review defects are not
closed merely because the source draft exists.

## Fresh execution evidence

Environment: Debian kernel **6.12.90+deb13.1-amd64**, 12 logical CPUs;
Node **24.22.2**, Python **3.13.5**, aiohttp **3.14.5**, umask **0022**.
The normal PATH's Node 26 was not used for these checks. Node dependencies were
reused after comparing both package manifests and lockfiles; a temporary symlink
existed only in the new worktree and was removed afterward. No `npm ci` was rerun.
The existing gateway Python venv was used without modifying dependencies or writing
bytecode. This is not Python 3.12 CI parity or a fresh dependency-install test.

| Check | Result |
|---|---|
| Node tests, serial | **63 passed**, 0 failed/skipped |
| Backend unittest discovery | **85 passed** |
| Release installer fixtures | **7 passed** |
| TypeScript `--noEmit` | Exit 0 |
| Both exact CI ESLint scopes | Exit 0 each |
| Expo web export, two workers | Exit 0; **16 HTML routes, 53 files**, scratch output only |
| Prototype unit tests, ResourceWarning as error | **26 passed** |
| Real isolated Herdr suite | **8 passed**, 0 failures/errors/skips; 13.958 seconds |
| Independent prototype review | PASS; reviewer independently reran 26 unit tests |

Existing aiohttp AppKey/deprecation warnings remain. No Swift/iPhone build,
physical phone, real shutdown/wake/schedule or live SSH-terminal tests were run.

### What the real-core prototype proves

Installed **hc 0.1.18**, OpenRPC **1.3.2**, protocol generation **1**, matched live
handshake. Binary SHA-256:
`baa9d208d6400556a6e379152455fe1301e0e1acdbc114ff60b79d64425179cf`.

The reviewed bubblewrap 0.12.0 launcher used fresh HOME/XDG/state/socket, empty
environment, separate user/PID/network/mount namespaces, dropped capabilities and
read-only code/system libraries. Host credentials, home and Docker socket were
absent. Tests exercised real inventory; Unknown for unreported status; explicit
idle/working/blocked/error/done OSC events; the same program PID after observer
disconnect and core restart; fixture child `hc send` receipt and bounded
`hc wait --children`; nonzero exit and explicit stop; safe projection; offline
resnapshot; and absent-core behavior without **projection** autostart.

Only `hello`, `terminal.list` and `events.subscribe` with fixed parameters belong
to the projection allowlist. The test harness alone creates/stops its disposable
programs. All terminal evidence in `live-core.json` comes from synthetic fixtures.
No provider inference was run by this pass.

Independent review's nonblocking gaps: launcher failure/timeout/descendant cleanup
needs dedicated tests; fixed-fixture subprocess/evidence reads should receive byte
limits before reuse for arbitrary or credentialed workloads. The five-second
subscription deadline remains unsuitable for a durable fifteen-second-heartbeat
worker. Normal namespace teardown passed; do not claim all abnormal exits tested.

### Measurements, not production budgets

| Process scope | RSS before / after | Sample |
|---|---:|---|
| Existing Nodus API | 28,624 / 28,624 KiB | Separate three-second host samples |
| Existing terminal gateway | 40,560 / 40,560 KiB | Separate three-second host samples |
| Scratch core + reported holder | 12,796 KiB idle and active | Three seconds each; workload/monitor excluded |

Tick-based CPU readings rounded to 0 in these windows. This means below sampling
resolution, not zero cost. Existing applications and regression tests were also
running. No controlled production adapter, peak workload, network, UI responsiveness,
phone battery, disabled/idle/active soak or resource-budget claim is made.

## Reproduce safely and roll back

From the new worktree:

```sh
# Fixed, credential-free unit tests only; do not discover test_live.py directly.
(cd spikes/001-herdr-readonly && \
  PYTHONDONTWRITEBYTECODE=1 python3 -W error::ResourceWarning \
  -m unittest test_projection test_sandbox -v)

# Supply reviewed binary paths; use a NEW output filename.
PYTHONDONTWRITEBYTECODE=1 python3 spikes/001-herdr-readonly/run_sandbox.py \
  --bwrap /home/your-user/.hermes/cache/scratch/nodus-isolation/package/usr/bin/bwrap \
  --hc /home/your-user/.local/bin/herdr-core \
  --output "$TMPDIR/nodus-herdr-next-run.json"
```

The sandbox normally removes its processes and temporary state on exit. No Nodus
rollback command is needed because no Nodus code/configuration was deployed.
Do not run production release rollback or stop the host default core as part of
spike cleanup. Keep this local branch/evidence; do not merge or deploy it as a service.

## Evidence and open gates

Fresh evidence under [`evidence/herdr-revalidation-20261108/`](evidence/herdr-revalidation-20261108/):

- `preservation.json`: hashes, worktrees, services, route fingerprint, measurements,
  and the explicitly failed host-Herdr preservation comparison.
- `validation.json`: exact commands, exit codes, test summaries and log hashes.
- `live-core.json`: actual synthetic-runtime results.
- `cli-autostart.json`: isolated per-command autostart observations.
- `review.json`: independent prototype review verdict and limits.
- `final-check.json`: final unchanged Nodus/worktree checks and owner-retained host
  core identity after documentation and dependency-link cleanup. The later API RSS
  sample was 28,752 KiB, illustrating normal short-sample variation.

Historical real-agent evidence remains in `NODUS_HERDR_AGENT_TEST_RESULTS.md`:
Hermes/Astra answered and a deterministic wrapper relayed it; Codex failed for
credits; neither emitted native PSP status. That evidence is not a new run and
not autonomous delegation. Fresh inference requires a separate bounded approval.

Still open: backend draft acceptance and dedicated identity, approved additive UI,
private notification audience controls, Windows/Linux same-session SSH continuity,
phone acceptance, production performance and optional-module install/rollback.
The complete master-handover deliverable is **not** marked finished.
