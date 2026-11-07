# Nodus × Herdr — Phase 0 audit and Phase 1 proof

## Milestone verdict: PARTIAL — not a production integration

Repository audited at `5cec2dc0ccef27cf7886af652e841beb1063c0a0` on 2026-11-07.
Work is isolated on `spike/herdr-audit`; original `main` remains unchanged.
The disposable Herdr runtime proof works. Authenticated Codex/Hermes cooperation,
Windows client continuity, production owner authorization, UI and release gates
are **not** passed. Do not deploy this spike as a backend service.

Read before this work: `AGENTS.md`, exact Expo 57 reference,
`NODUS_AGENT_CONTEXT.md`, `CONTRIBUTING.md`, README, backend/terminal/release docs,
and `NODUS_HERDR_AGENT_HUB_MASTER_PROMPT.md`. No existing Nodus runtime code,
installer, route, provider configuration or service was changed.

## 1. Actual checkout and deployment

- No Nodus Git checkout was found in the workspace or inspected source locations.
  Existing home-directory Nodus folders were release staging artifacts. After
  owner-authorized GitHub login, the private repository was cloned to
  `/home/your-user/hermes-workspace/nodus`; a separate worktree was created at
  `/home/your-user/hermes-workspace/nodus-herdr-spike`. This is a fresh source
  checkout, **not a claim to have recovered an unknown newer development tree**.
- Clean initial branch: `main`, HEAD `5cec2dc`; 272 tracked files. Baseline
  verification found all tracked hashes unchanged after tests/build.
- Installed web selection is **1.1.3-motion.1**, from
  `/etc/systemd/system/power-control-api.service.d/30-nodus-release.conf`.
  README, release workflow and release guide instead describe **1.1.2**;
  `package.json` still has package version **1.0.0**. Do not deploy a rebuilt
  1.1.2 web export over the newer installed frontend.
- Installed `api.py`, `owner_accounts.py`, `http_security.py`, `legacy_v4.py`
  and `terminal_gateway.py` match the checkout byte-for-byte (SHA-256 checked).
  The installed web release directory is not readable by the normal account;
  its full asset-manifest equivalence was **not** established.
- Python API: root-owned system service, PID 1182, loopback 8766.
  Terminal gateway: `power-terminal`, PID 1183, loopback 8767. The same PIDs
  remained active after the proof; both `/v1/health` endpoints returned
  `{"apiVersion":1}` before and after. This is liveness, not a hardware test.
- Existing Tailscale Serve routes: 8443→8766; 8444→8767; unrelated
  443→9120 and 8445→4098. Serve reported tailnet-only. Routes were read, not
  changed; no Funnel or public listener was added. Unrelated wildcard listeners
  were observed but their application security is outside this scoped audit.
- Existing Herdr processes under `lancious` (PIDs 24268, 24274, 25637) remained
  present. No inventory/screens from their sessions were read and none were
  restarted. The account belongs to sudo/docker groups, so it is **not** a
  production least-privilege service identity merely because its UID is nonzero.
- Credential **permissions/locations only** inspected: Hermes `.env` and Codex
  `auth.json` mode 0600; Herdr state/runtime dirs 0700; terminal config 0640
  root:`power-terminal`, key directory 0750. No private values were copied.

## 2. Architecture and future seams

### Authentication and process ownership

`State.authenticate()` (`backend/api.py:137–147`) accepts legacy pairings and
owner sessions. Agent Hub must additionally use the owner-only membership check
in `backend/owner_accounts.py`; a valid pairing alone is not sufficient.
Revocation/expiry must apply on every snapshot request and during any later
stream. Do not cache the owner's authorization in a long-lived worker.

The terminal gateway deliberately kills its SSH process on disconnect or expiry
(`backend/terminal_gateway.py:156–190`). That behavior is appropriate for the
existing feature and must remain unchanged; it must **not** become Herdr's
session ownership model. A metadata viewer must never own/kill an agent.

### Same-origin routes

The gateway's terminal routes precede its fixed-upstream catch-all
(`backend/terminal_gateway.py:195–228`). A bounded future
`GET /v1/agent-hub` can use that existing proxy. Do not add public ports or raw
Herdr forwarding. Its upstream client has a 30-second total timeout, so this
is not an unmodified SSE transport. It forwards only Authorization,
Content-Type and Accept—not Origin. Any future mutation/stream requires an
explicit origin/CSRF design, not an assumption that the upstream sees Origin.

Keep Herdr I/O out of the controller's state transaction and request path.
`backend/api.py:473–553` holds shared state for current operations. A stalled
Herdr socket must never delay power control or revocation. A separate bounded
projection process is the proposed seam; its identity/IPC policy still needs
review. Root API must not launch `hc` or gain general shell permissions.

### Frontend (not changed)

Insert Agent Hub before Settings in `workspace-sidebar.tsx` and `bottom-nav.tsx`;
also update `use-motion-router.web.ts` tab order and `page-metadata.tsx` titles.
Retain `ScreenShell`, themes, focus semantics, reduced-motion behavior and
existing routes. Resolve `ProfileGate`'s selected-controller requirement
explicitly. Expo produces static route HTML; no universal SPA fallback exists.

### Notifications (not changed)

Current notices are global while preferences/destinations are pairing-scoped
(`backend/api.py:238–254`). Adding owner-only Herdr details directly to that list
would expose them to legacy pairings. Background ntfy delivery checks token
membership but does not call owner-session expiry validation (`:295–344`).
Before Phase 4, implement audience and expiry tests plus event dedupe/rate limits.
Never turn a terminal exit or scraped text into a claimed AI task completion.

### Install/rollback (not invoked)

`release/install.py` is an allowlisted upgrade for existing v4 controllers,
not a fresh-server installer. It restarts both existing services during install
and rollback; this is not an acceptable independent disable path for Agent Hub.
`package-release.py` has an explicit backend allowlist, so a new module would
not ship automatically. The optional adapter needs separate fixture-tested
setup, disable, uninstall and rollback before release. Current rollback restores
files/restarts services without independently verifying post-rollback health.

## 3. Version/protocol facts and mismatches

- Installed **hc 0.1.18**; binary SHA-256:
  `baa9d208d6400556a6e379152455fe1301e0e1acdbc114ff60b79d64425179cf`.
- `hc schema` reports OpenRPC API version 0.1.18, protocol generation 1.
  A live `hello` in the isolated core confirmed both. The online master
  changelog still ended at 0.1.17: installed schema/live replies take precedence.
- Upstream source inspected at `9ce385d9c8abb041dd4437476d770365b3fb5282`.
  References: [security](https://github.com/herdrdev/herdr-core/blob/master/docs/security.md),
  [API/events](https://github.com/herdrdev/herdr-core/blob/master/schema/README.md).
- Plain transport is line-delimited JSON-RPC. `events.subscribe` supplies a
  snapshot, then notifications; heartbeat every 15s, `missed` carries a fresh
  snapshot. Sequence numbers restart with each core process—never treat them
  as durable cross-restart cursors. Reconnect must replace the snapshot.
- Status is OSC 7501 (`state=working`, etc.), not inferred from terminal text.
  Unreported status and post-exit cleared status are null. A nonzero exit is
  process failure; zero exit alone does not prove an AI task succeeded.
- A framed observer disconnect and core restart preserved the **same** test
  terminal address and program PID. This was Linux-local, not Windows/SSH.
  A host reboot was not performed and is not equivalent to core restart.
- Installed **Codex 0.154.0 rejects `--no-daemon`**, although installed
  `hc --skill` says it is required to keep commands inside hc. Codex's `psp`
  feature is under development and currently false. Do not silently enable it
  or assert supported daemon ownership/status integration. This needs a
  separate compatibility proof before authenticating a Codex worker.
- Live Hermes non-secret settings read through `hermes config get`:
  provider `agentrouter`, endpoint `https://agentrouter.org/v1`, transport
  `codex_responses`, key_env `AGENTROUTER_API_KEY`; current model **gpt-6.1-sol**,
  not the handover's earlier verified **gpt-6-astra**. No settings changed.
  This observation does not amend the intended agent roster or prove an API call.

## 4. Real isolated proof

See [`spikes/001-herdr-readonly`](../../spikes/001-herdr-readonly/).
The launcher runs reviewed Debian bubblewrap 0.12.0 as UID/GID 1000 with separate
user/PID/network/mount namespaces, dropped capabilities, an empty environment,
fresh HOME/XDG/state/socket paths, read-only code, and no host home/config,
Docker socket, SSH keys or provider credentials. `/usr` is read-only for system
binaries/libraries. Only disposable `/work` is writable. There is no TCP listener.
The host is still shared hardware/kernel; this is not a VM or a production
service-account deployment. Bubblewrap was unpacked in scratch, not installed
system-wide. No upstream install script was piped into a shell.

Eight real-core tests passed; the initial six also passed in repeated runs:
1. Live handshake/inventory; unknown/null status; private socket parent ownership.
2. Ordered idle/working/blocked/error/done events from an explicit OSC fixture.
3. Framed observer disconnect and core restart preserve terminal identity/PID.
4. A real hc child sends a bounded report to its parent; parent receives it and
   uses `hc wait --children all` (both programs are deterministic Python fixtures).
5. Nonzero exit 7 and explicit stop, without inventing task success.
6. Short idle/active resource samples; teardown stops only the scratch core.
7. Actual safe projection CLI + event consumption, offline/resnapshot and private
   name/path omission against the real scratch core.
8. Absent-core response is offline; the projection never autostarts it.

The read-only client/projection and sandbox launcher also pass 26 unit tests
with ResourceWarnings treated as errors. These cover default-disabled no I/O,
allowlisted calls, compatible/incompatible transport, malformed and oversized
frames, Unix peer/parent ownership, bounded retention, stale/offline states and
secret suppression. The CLI is one-shot; its bounded subscription primitive
has a five-second read deadline, shorter than the real 15-second heartbeat.
It is not a production continuous event worker.

The harness uses mutating hc APIs **only inside this sandbox**; those calls are
not part of the read-only projection's allowlist. It reads no real terminal
transcripts. Synthetic saved output was examined once to diagnose a fixture
argument-index error, then the corrected tests were rerun.

**Not done:** authenticated Codex/Hermes model sessions, agent-to-agent AI
cooperation, Windows Herdr remote attach, mobile UI, approvals, notification
bridge, production auth/identity/limits, deployment and hardware acceptance.
No provider inference was launched as part of this runtime proof. Phase 1's
full agent-cooperation gate therefore remains open.

## 5. Baseline and measurements

Evidence: [`baseline.json`](evidence/herdr-phase0-1/baseline.json),
[`live-core.json`](evidence/herdr-phase0-1/live-core.json), and
[`live-projection.json`](evidence/herdr-phase0-1/live-projection.json),
[`post-spike-tests.json`](evidence/herdr-phase0-1/post-spike-tests.json), and
[`final-prototype-tests.json`](evidence/herdr-phase0-1/final-prototype-tests.json).
Final raw runtime results: [`final-live-core.json`](evidence/herdr-phase0-1/final-live-core.json);
unchanged runtime source/service checks: [`final-preservation.json`](evidence/herdr-phase0-1/final-preservation.json).
The last run adds exact frame-boundary, EOF and real slow-drip tests, and asserts
child-wait completion rather than merely recording its response.
Frozen-head CI also completed successfully:
[Build releases 42334129605](https://github.com/Lanciouss/nodus/actions/runs/42334129605).
That run predates these unpushed spike files and does not test them.

| Check | Observed result |
|---|---|
| Node unit tests | 63 passed |
| Python backend | 85 passed with explicit umask 0022 |
| Python release fixtures | 7 passed with explicit umask 0022 |
| TypeScript | Passed before/after export |
| Exact CI ESLint scopes | Both passed |
| Expo web export | 16 static HTML routes; 53 files; no missing local references |
| Existing tracked files | 272 hashes unchanged in baseline checkout |
| Prototype unit tests | 26 passed |
| Real-core tests | 8 passed; no failures/errors/skips |

Baseline used Node 24.22.2 and Python 3.13.5 + aiohttp 3.14.5; CI's Python 3.12
parity is unverified. Under the host's initial umask 0002, installer fixtures
were group-writable and rejected: backend 5 failure entries plus 3 errors
across 6 methods, release 1 error. Changing only test subprocess umask to 0022
made both suites pass; no validator/test/source was weakened. Existing npm and
aiohttp deprecation/AppKey warnings remain.

Hardware: Debian Linux 6.12.90+deb13.1-amd64, Ryzen 5 3600, 12 logical CPUs,
15,927 MiB RAM; initial available memory 11,695 MiB, no swap in use, 28 GiB free
on the workspace filesystem. Other host applications were running.

| Short sample | RSS | CPU (% of one core) | Window |
|---|---:|---:|---:|
| Existing Nodus API, before prototype | 27,128 KiB | 0.2 | 5 seconds |
| Existing terminal gateway, before prototype | 39,680 KiB | 0.0 | 5 seconds |
| Scratch core + reported holder, idle | 12,892 KiB | 0.0 | 3.001 seconds |
| Scratch core + reported holder, active fixture | 12,892 KiB | 0.0 | 3.000 seconds |

The table uses the initial six-test evidence. The eight-test integration run
measured 12,792 KiB for both samples and 0.000% / 0.333% idle/active CPU over
three seconds; see `live-projection.json`. This variation is expected in short
samples. The final review-strengthened run measured 10,624 KiB and 0.000% CPU
in both short samples (`final-live-core.json`), reinforcing that these are not
stable production budgets.

Numbers come from `/proc/<pid>/stat`; CPU is tick delta / wall time, RSS is pages
× page size. Scratch samples exclude the workload and monitor; values below
one scheduler tick round to zero. These are not peaks, benchmarks of real model
work, production adapter overhead, network measurements, FPS or battery claims.
No production integration was installed, so its before/after overhead cannot
be reported. Longer controlled disabled/idle/active benchmarks remain a gate.

## 6. Safe next increment and rollback

Recommended next backend seam: owner-only `GET /v1/agent-hub`, bounded cached
snapshot from a separately constrained non-root worker. Start without SSE or
mutations. Proposed files: `backend/herdr_adapter.py`,
`backend/test_herdr_adapter.py`; later `src/app/agent-hub.tsx`,
`src/data/agent-hub-api.ts`, and navigation/title tests. Default disabled,
zero worker/listener overhead when off. No raw socket or browser-selected command.

Before production work: resolve Codex ownership compatibility; approve a
least-privilege identity and narrow projection IPC; validate one bounded
Codex and Hermes session with authorized credentials and supported status;
verify owner-only auth/revocation, offline isolation and secret filtering.
Leave existing Hermes configuration alone. Prefer Herdr's documented connection
instructions until an actual desktop protocol handler is verified.

Rollback for **this milestone**: stop the local sandbox invocation; its PID
namespace exits and its temporary directory is removed. No production files,
services, routes, schedules, pairings or sessions need restoration. Existing
Nodus runs independently because nothing imports or packages the spike. Keep
or remove this worktree only after preserving any desired changes. Do not run
Nodus release rollback, `hc server stop` against the default session, or alter
Tailscale to undo an offline prototype.

Changes are limited to the spike directory, this audit/evidence directory and
a short verified-facts addition to `NODUS_AGENT_CONTEXT.md`. Existing runtime
source and the original `main` checkout remain unchanged. An independent review
found no blocking security/correctness issues in the prototype; production
authorization and deployment remain outside this review.

No private config backup was copied into the repository. Read-only route,
service identity, release selection and source hashes establish the baseline;
a full privileged configuration backup requires a separately approved rollout.
