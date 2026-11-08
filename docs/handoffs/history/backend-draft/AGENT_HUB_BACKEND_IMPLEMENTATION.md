# Agent Hub backend implementation handoff

## Status and scope

**Implemented and locally verified, including an isolated real-core component
probe; final independent re-review pending. Not committed or deployed.** Branch `feature/agent-hub-backend`, base `5cec2dc`, worktree
`/home/your-user/hermes-workspace/nodus-agent-hub` only. Original `nodus` and
`nodus-herdr-spike` Git working trees were clean at the final read-only check.

The user rejected the proposed UI. **No frontend files, screens, navigation or
mockup code were changed or copied.** This backend is independent of that proposal.
The installed Nodus, Herdr and provider configuration remain unchanged. No
production Herdr socket/screen access, inference, credentials, real power tests,
external notifications, service restart, account creation or privileged command
was used. The installer tests below are sandboxed fixtures, not host installs.

Final DTO: **[docs/agent-hub-api.md](../agent-hub-api.md)**. Preferences are left
UI-local. All quick-control capabilities are false; there are no mutation routes.
This delivers the read-only backend phase, not the full master handover acceptance.

## Files and trust boundary

- `backend/agent_hub.py`: root-side protected-file reader, strict schema validation,
  safe connection states, counts and generation/cursor polling. No core socket,
  subprocess, command execution or collector imports.
- `backend/agent_hub_worker.py`: optional separate unprivileged collector, fixed
  subscription, epoch resets, bounded metadata/activity, atomic publication,
  exponential retry, clean signal shutdown, singleton lock and offline check.
- `backend/herdr_readonly.py`: reviewed spike transport/projection reused with its
  tests; added cancellable idle waiting before the existing frame deadline.
- `backend/api.py`: additive owner-only GET routes and optional local configuration.
  Reuses existing owner token authentication/expiry/revocation. Authorizes before
  file I/O, releases the controller lock, then reauthorizes before responding.
  Private queries are omitted from access logs. Optional module absence cannot
  prevent original device-control startup.
- `backend/nodus-agent-hub-worker.service`: uninstalled optional service template.
- Tests: `test_agent_hub.py`, `test_agent_hub_http.py`,
  `test_agent_hub_gateway.py`, `test_agent_hub_worker.py`, `test_herdr_readonly.py`.
- No changes to `owner_accounts.py`, `terminal_gateway.py`, existing notification
  logic, original installers or frontend. The gateway's existing bounded proxy
  was exercised with real HTTP requests; SSE was deliberately not added.

The collector—not the root API—has same-account core authority. Herdr's socket is
**not** a read-only security boundary or sandbox. The worker uses only fixed
`hello {generation:1, framed:false}` and `events.subscribe {labels:{}}`; the reused
transport also permits fixed `terminal.list {all:true, labels:{}}` for its tested
one-shot diagnostic. It refuses every other operation or non-fixed parameter.
No CLI/core launch occurs. Every connection checks private same-user socket
parent, socket ownership and Linux `SO_PEERCRED`. Root clients are refused.

Compatibility is pinned to reviewed installed **hc 0.1.18 / protocol generation 1**.
This is grounded in the earlier spike's installed schema and isolated real-core
hello evidence, not a new production probe. See the separate spike's
`spikes/001-herdr-readonly/README.md` and
`docs/handoffs/NODUS_HERDR_PHASE0_1_AUDIT.md`. This implementation run used **fake
Unix-core integration** initially. The parent subsequently ran the new isolated
real-core component proof recorded in AGENT_HUB_PARENT_VERIFICATION.md. Neither
that proof nor the older core evidence is a production service/model test.

### Data and resource limits

- At most 64 sessions, 32 public safe activity records; counts describe retained
  sessions only. The reused projection additionally has its own bounded 32-record
  safe event ring. Raw input is bounded by a 256 KiB frame and discarded after
  projection. No transcript storage or screen reads.
- File snapshot at most 65,536 bytes. Config at most 4,096 bytes. HTTP queries at
  most 160 characters and two fields. Maximum retained DTOs fit below 65,536 bytes.
- JSON duplicate keys, nonfinite numbers, booleans masquerading as integers,
  unknown fields/enums, malformed IDs/cursors, future observations, bad record
  counts and inconsistent event sequences are rejected.
- File reader walks all path segments with `O_NOFOLLOW`, pins directory FDs,
  rejects special files/symlinks/hardlinks, checks UID/mode/size, bounds reads and
  compares file identity/metadata before/after reading and against the pathname.
  Final directory must be owner 0700 and file owner 0600. Ancestors must be root
  or expected owner, with no group/world write before an owner-0700 ancestor has
  already excluded other accounts. Same-account adversaries are not a separate
  security principal. ACL/sudoers policy still needs operator review.
- Publication is unique sibling temporary file + flush/fsync + atomic replace
  + directory fsync. Failed pre-replace writes preserve the old snapshot. A
  concurrent reader sees a complete old or new file; a racing replacement during
  its read is rejected. The worker holds a nonblocking 0600 singleton lock.
- Connect/RPC/frame deadline: five seconds. Idle wait: 30 seconds, cancellable in
  250 ms steps. Tests include a real 5.1-second quiet interval beyond the frame
  deadline. Backoff is 1, 2, 4, 8, 16, 30 seconds, capped at 30; stable connections
  reset it. Processing includes a 50 ms stop-aware wait per message (max 20/s).
- Activity writes coalesce to at most once/second within the connected loop;
  connection transitions also publish. Quiet streams follow the core heartbeat
  (about 15 seconds). A single event shortly after a write can wait for the next
  heartbeat to publish. This is bounded monitoring, not a realtime approval UI.
- Stale when publication age exceeds 30 seconds or core observation age exceeds
  45 seconds. Offline/incompatible may independently be stale. Future publication
  beyond five seconds is rejected. Wall-clock adjustment can temporarily force a
  safe unconfigured/stale state; timestamps are local observations, not source time.
- Reconnect and authoritative missed-event snapshots rotate generation and salt,
  rebuild inventory and clear activity. Sequence gaps force reconnect/resnapshot.
  Unknown statuses remain Unknown; process exit never implies AI task success.
- No Agent Hub background worker/socket/config lookup when API configuration is
  absent. A GET can construct an empty DTO but never creates a collector.

## Initial verification — before independent review fixes

The results below preserve the initial implementation checkpoint. Later targeted
fixes and parent reruns are recorded in
[AGENT_HUB_PARENT_VERIFICATION.md](AGENT_HUB_PARENT_VERIFICATION.md): 143 backend
tests, 34 strict Hub tests, 7 installer fixtures and the isolated real-core
component probe passed. Final independent re-review is pending.

All commands ran from the dedicated worktree with:

```sh
umask 0022
export PYTHONDONTWRITEBYTECODE=1
```

Runtime actually used: Python **3.13.5**, `/opt/power-control-terminal/bin/python`,
aiohttp **3.14.5**, Node **v26.8.1**. The default Python lacks aiohttp. No dependency
installation was necessary. The new worktree initially lacked `node_modules`:
Node tests failed with `Cannot find module 'typescript'`, and npx tsc refused a
missing package. After verifying identical `package-lock.json` with the untouched
main checkout, tests used a temporary worktree-only symlink to its existing
`node_modules`. No dependency files were modified. The symlink was removed after
verification; re-create it or install dependencies independently to rerun Node.

Baseline supplied/verified by the parent at main: Node 63 passing, backend 85
passing, installer 7 passing, tsc passing. Final execution here:

| Exact command | Actual final output |
|---|---|
| `/opt/power-control-terminal/bin/python -m unittest discover -s backend -p 'test*.py'` | `Ran 135 tests in 41.268s` / `OK` |
| `node --test --test-concurrency=1 tests/*.test.cjs` | tests 63, pass 63, fail 0, cancelled 0, skipped 0, todo 0; duration_ms 4890.450858 |
| `npx --no-install tsc --noEmit` | no diagnostics, exit 0 |
| `/opt/power-control-terminal/bin/python -m unittest discover -s tests -p 'test_release_install.py'` | `Ran 7 tests in 0.124s` / `OK` |
| `/opt/power-control-terminal/bin/python -W error::ResourceWarning -m unittest discover -s backend -p 'test_agent_hub*.py'` | `Ran 26 tests in 11.223s` / `OK` |
| `systemd-analyze verify backend/nodus-agent-hub-worker.service` | no diagnostics, exit 0; **not a service start** |
| `git diff --check` | no diagnostics, exit 0 |

135 backend tests comprise the original 85 plus 50 added/ported tests: 24 reviewed
transport/projection tests and 26 new boundary/HTTP/gateway/collector tests. The
existing gateway emits aiohttp `NotAppKeyWarning` and some existing tests emit
`DeprecationWarning` about bare handlers. These are not new product regressions.
Four generic `Agent Hub worker unavailable.` messages in worker tests are
intentional invalid-config cases, not uncaught failures. ResourceWarning-strict
new tests passed. No production resource/latency benchmark is claimed.

Important exercised failures: absent/malformed/oversized/duplicate-key/deep JSON,
symlink directory/file, FIFO, hardlink, wrong UID, permissions, replaced file,
stale/offline/incompatible, future clocks, event-ring truncation/cursor gap,
reconnect/core sequence reset, duplicate status, same-session explicit status,
unknown status, finished-not-success, root/extra-group identity rejection,
worker cancellation/retry, file publication failure/concurrent polling,
owner expiry/revocation (including revocation during file read), denied legacy
clients, no-store, denied methods, sanitized logs, maximum response bounds,
missing optional module and existing controller/gateway continuity.

Private events left controller state byte-for-byte unchanged across repeated
polls. A patched external publisher was never invoked. Gateway tests exercised
owner 200, legacy 403, revoked 401, resume cursor and existing legacy device 200.

### Incremental TDD evidence

New behavior was added in red/green slices, not all implementation first. Each
row names the command family and the observed missing behavior, followed by a
passing rerun before the next slice. Later verification-only tests exercise
already implemented boundaries and are not falsely labeled new red cycles.

Common command: `/opt/power-control-terminal/bin/python -m unittest discover -s backend -p '<pattern>' -v`.

| Pattern / slice | Observed RED | GREEN |
|---|---|---|
| `test_agent_hub_http.py`: disabled owner route | legacy request was 404, expected 403 | owner-only disabled reply; original devices still work |
| `test_herdr_readonly.py`: reuse reviewed spike | implementation missing; 24 tests collected (9 failures/21 errors including subtests) | all 24 passed after reviewed source reuse |
| `test_agent_hub.py`: file-to-overview | `snapshot boundary missing` | metadata/counts pass |
| same: strict untrusted schema | returned online for hostile schema; 22 failures/2 errors | rejected generically |
| same: protected filesystem | accepted symlink | reject symlink/modes/FIFO/hardlink/UID/race; safe fixture passes |
| same: freshness | absent reported unconfigured, expected offline | distinct offline/stale/incompatible |
| HTTP: enabled feed and cursor | configured reader still returned disabled | owner poll/resume/validation/expiry pass |
| HTTP: method/log safety | HEAD 501, expected 405 | 405/no-store and no raw query in log |
| worker: atomic file | `unprivileged worker missing` | private atomic publication, old preserved on failure |
| worker: actual fake Unix RPC | `collector missing` | hello/subscription -> metadata -> status/finished |
| worker: epoch/ring/gap | `reconnect reset missing` | salted reset, bounded/deduped feed, gap closed |
| worker: idle policy | `idle follower missing` | actual >5-second quiet stream/cancel/timeout |
| worker: lifecycle/backoff | `worker lifecycle missing` | two fake-core connections + clean stop; 1..30-second schedule |
| snapshot: API config | `API configuration missing` | strict opt-in config/default OFF |
| worker: CLI/config | `worker entrypoint missing` | disabled/check/no socket + identity/config rejection |
| HTTP: configured startup | missing constructor parameter | unconfigured optional subsystem, controller intact |
| worker: singleton | `singleton lock missing` | nonblocking lock/release/symlink refusal |
| HTTP: optional code absence | ModuleNotFoundError during server constructor | startup preserved |
| snapshot: future observations | future status accepted online | rejected generically |
| worker: optional unit | `optional service template missing` | fixture assertions + systemd offline parser pass |
| snapshot: huge integer timestamp | `OverflowError: int too large to convert to float` | range checked before float conversion; unconfigured, no exception |

Test-only corrections: initial HTTP helper import also collected its three source
base tests; replaced with module import. A fixture incorrectly assumed device ID
`server`; corrected to compare with the actual FakeAdapter (`node1`). Filesystem
checks initially rejected the scratch cache's group-writable ancestor despite an
earlier owner-0700 barrier; the implementation now explicitly models that barrier
without changing host permissions. No production validator was changed merely
to permit an insecure public parent.

## Initial offline staging (historical pre-review payload, not installation)

This archived staging tar predates the targeted review fixes and is not the
current reviewed candidate. Use current source plus the refreshed source manifest
for any new staging, and do not deploy this historical tar.

A disposable bundle was staged under:
`/home/your-user/.hermes/cache/scratch/nodus-agent-hub-stage.69ZB43`.
All six payloads passed `sha256sum -c SHA256SUMS`. The corresponding `.tar` SHA-256:
`48c642e55fff389a1024bd5632fb2c991d917328202076bbe50383c97a8ba5ff`.
Scratch artifacts are disposable and may be pruned. Source payload hashes are
recorded in [AGENT_HUB_SOURCE_SHA256SUMS](AGENT_HUB_SOURCE_SHA256SUMS).
Hashes are integrity evidence, not signatures or authorization to deploy.

Reproducible staging commands (no installed-state writes):

```sh
stage=$(mktemp -d "$TMPDIR/nodus-agent-hub-stage.XXXXXX")
mkdir "$stage/worker" "$stage/controller"
install -m 0644 backend/agent_hub.py backend/agent_hub_worker.py backend/herdr_readonly.py "$stage/worker/"
install -m 0644 backend/api.py backend/agent_hub.py "$stage/controller/"
install -m 0644 backend/nodus-agent-hub-worker.service "$stage/"
(cd "$stage" && sha256sum worker/*.py controller/*.py nodus-agent-hub-worker.service > SHA256SUMS && sha256sum -c SHA256SUMS)
tar -cf "$stage.tar" -C "$stage" .
sha256sum "$stage.tar"
```

No production config/provider keys/core state/screens enter this bundle. There is
**no automatic installer**, release promotion, service activation or production
repair/rollback test in it. The controller folder is a review candidate overlay,
not a fresh-server install. Compare installed code/dependencies before any future
use; base main `api.py` SHA-256 was
`3d03aadb98258d2ee623a2061f1102d698c819bbbe578a5e91ee93dd27a78041`.
If installed baseline differs, stop and reconcile rather than overwrite it.

## Future operator setup — approval required, NOT executed

1. Obtain independent code/security review and approval for the deployment window.
   Audit the actual deployed release selection and preserve its code/unit/config
   rollback references. Do not use the old installers to blindly promote this
   worktree: they restart services and do not package this optional module.
2. Use an already approved dedicated `nodus-agent` user/group with **no** root,
   sudoers, docker/lxd, controller keys, broad ACLs or supplementary access. The
   worker refuses any supplementary group other than the primary GID. A normal
   desktop account with sudo/docker is deliberately rejected. Review direct
   sudoers/ACL grants separately: group validation cannot discover all authority.
3. Herdr must independently run as that same least-privilege identity, with its
   approved socket in a private owner-0700 directory such as
   `/run/nodus-herdr/core.sock`. This integration does not provision, autostart,
   migrate or stop a core. **Do not point it at the current privileged desktop
   account's core**, loosen its socket permissions or copy its credentials.
4. Install reviewed worker code (three `worker/*.py` payloads) in a root-owned,
   non-writable `/opt/nodus-agent-hub/<reviewed-version>/` and set the independently
   reviewed `current` selection. Install the unit only after approving its paths.
   Template has no boot-enable section; do not assume `enable` is supported.
   Memory/CPU/FD/task limits are conservative configured ceilings, not measured
   performance guarantees. Validate on actual hardware before unattended service.
5. Create `/var/lib/nodus-agent-hub` and `/run/nodus-agent-hub`, owner `nodus-agent`,
   mode 0700. Put a mode-0600, same-owner **worker** config at
   `/var/lib/nodus-agent-hub/worker.json`:

   ```json
   {"enabled":true,"socketPath":"/run/nodus-herdr/core.sock","snapshotPath":"/run/nodus-agent-hub/snapshot.json"}
   ```

   The exact disabled config is `{"enabled":false}` (no extra fields).
   Run as that dedicated identity, without starting a collector:

   ```sh
   /usr/bin/python3 -B -E -s /opt/nodus-agent-hub/current/agent_hub_worker.py --config /var/lib/nodus-agent-hub/worker.json --check
   ```

   Exit 0 validates configuration/identity/snapshot parent only. It deliberately
   does **not** connect to the socket, verify core compatibility or publish a file.
   No arguments also exits 0 silently with no application I/O.
6. Place reviewed `api.py` plus `agent_hub.py` beside the selected root API code;
   do **not** install/import worker or core transport into the API execution path.
   Create root-owned `/etc/nodus-agent-hub` 0700 and `api.json` 0600 with exactly:
   `enabled: true`, `snapshotPath: /run/nodus-agent-hub/snapshot.json`,
   `workerUid: <actual numeric UID from id -u nodus-agent>`,
   `hostLabel: Agent host`. Use JSON booleans and integer UID, not strings.
   The UID placeholder above is intentionally not a runnable JSON file.
   Set `NODUS_AGENT_HUB_CONFIG=/etc/nodus-agent-hub/api.json` in the selected API's
   reviewed service environment. No setting means disabled. API configuration is
   loaded at startup; changing it requires a separately approved API restart.
7. Only after approval, start the optional worker using normal operator service
   management. It publishes one protected file, no listener. Verify owner GETs
   and legacy denial through the private existing gateway, confirm no public
   route changes and measure resources. Core connection failure must leave device
   controls intact. No real power operation is needed to test the metadata path.

### Disable, repair and rollback

- Stop only `nodus-agent-hub-worker.service`; never stop the core or original Nodus
  device services to disable collection. Its graceful path publishes offline;
  systemd's runtime-directory removal then makes the API report offline. It has
  no child agents to terminate and cannot send stop commands.
- For fully disabled API status, remove its optional environment setting (or use
  root config `{"enabled":false}`) and schedule an approved API restart. No
  background Hub work is created by the API either way. No state migration or
  deletion of pairings, settings, schedules or Herdr sessions is necessary.
- Repair by verifying payload hashes, owner/mode/UID and exact schema/version.
  Never print raw socket replies or follow arbitrary paths from error messages.
  Unknown status is expected when a program does not emit PSP.
- Roll back worker code to the saved reviewed selection while worker is stopped;
  remove only its own generated runtime snapshot/lock if necessary. Restore the
  previous API code/environment selection if reverting the route addition. Avoid
  restoring controller state: this module never mutates it.
- Startup, malformed/absent core, reconnection, singleton, clean stop, metadata
  replacement and staging checks are fixture-tested. Actual service install,
  disable/repair/rollback and resource ceilings remain **unexecuted operator
  gates**, not claimed passed by these instructions.

## Remaining gates / explicit limits

- Independent parent/security review; no commit until approved.
- Dedicated execution identity/core provisioning and actual service sandbox,
  installed release compatibility and production install/repair/rollback.
- Actual dedicated-identity worker CLI/service integration. The new parent
  real-core component chain passed, but the production CLI correctly rejected
  this caller's supplementary groups; its guard was not weakened.
- Real hardware disabled/idle/active resource comparison and sustained-load soak.
- Frontend work, actual phone/browser UI, Windows/Linux client continuity,
  provider-backed Codex/Hermes cooperation and host reboot semantics.
- Native desktop handoff/deep links, project/tool labels, remote hosts, durable
  activity history, preferences persistence, approval/stop/start/send actions.
- External/ntfy Agent Hub delivery intentionally **not implemented**. The private
  bounded owner-only activity feed is the notification-related deliverable.

Do not mark the master handover's UI, Windows, AI cooperation, performance or
production rollback acceptance gates passed from this backend evidence.
