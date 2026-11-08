# Agent Hub — independent review and parent verification

## Status

**First re-review found one remaining low-severity response-sanitization gap; final targeted fix pending. Not approved for deployment.** All work is confined to
`feature/agent-hub-backend` at `/home/your-user/hermes-workspace/nodus-agent-hub`.
The proposed UI was rejected; its separate draft is not part of this backend.
No commit, push, merge, service activation, production socket access, credentialed
inference or installed-code write has been performed in this review.

## Independent review findings

Two independent reviewers returned `passed: false`. Neither found a demonstrated
security bypass or raw-metadata disclosure; this is not a general security guarantee.

1. **Freshness after lock contention (medium).** Both HTTP projections calculated
   freshness before reacquiring the controller state lock. A snapshot aged 29.5s
   followed by 1s lock contention was returned online/nonstale after 30.5s.
   Required fix: protected read and query validation outside the lock, then owner
   reauthorization and pure freshness projection immediately before the response.
2. **Malformed request logging (low).** `urlparse` in the global `log_request`
   hook raised on a malformed absolute request target while trying to send 400,
   causing a connection close instead. The unsupported-method path needs the same
   exception-safe treatment. Required tests include sanitized logs and request-slot
   recovery, including when Agent Hub is disabled.
3. **Signal shutdown (medium).** SIGTERM/SIGINT invoked `Event.set()` from the
   handler while `Event.wait()` could already own its non-reentrant lock. A
   deterministic subprocess/trace-hook reproduction hung; a lock-free control
   exited. Required fix: no lock acquisition inside signal handlers and an
   actual-signal regression, not merely a second thread setting the event.

The three targeted fixes are implemented with failed-before/passed-after
regressions. API freshness is projected after final owner reauthorization, URL
error/log paths are guarded, and worker signal handlers only set a boolean flag.
Parent regression reruns passed; final independent re-review remains pending.

## Parent regression checks before fixes

- Backend: **135 tests**, 41.347s, `OK`.
- Node: **63 tests**, 63 passed, zero failed/skipped, 4861.72679ms.
- TypeScript: existing dependency `tsc --noEmit`, exit 0, no diagnostics.
- Installer fixtures: **7 tests**, 0.149s, `OK`; not a real install.
- `systemd-analyze verify backend/nodus-agent-hub-worker.service`: exit 0.
- Five source payloads matched `AGENT_HUB_SOURCE_SHA256SUMS` before review fixes.

Commands used `umask 0022`, `PYTHONDONTWRITEBYTECODE=1`, and the existing compatible
`/opt/power-control-terminal/bin/python`. Node checks used a temporary worktree-only
`node_modules` symlink after verifying identical lockfiles; it was removed afterward.
Detailed temporary logs: `$TMPDIR/nodus-agent-hub-parent-verification/`.

## Real-core probe — scope and initial findings

A new disposable probe reuses the prior reviewed bubblewrap launcher. It exposes
no host home/configuration, has no network routes, drops capabilities, and uses
fresh scratch HOME/state/socket. Installed **hc 0.1.18** confirmed an empty core;
every completed attempt confirmed scratch-core stop. No provider was contacted.

The actual worker CLI refused the current caller as intended: the caller's
supplementary groups remain visible as overflow group IDs in an unprivileged
user namespace. **The production identity guard was not weakened.** A dedicated
service-account startup is therefore not established by this probe.

The follow-up component probe runs the real `Collector.run` in that empty
namespace and follows real core → metadata file → authenticated local HTTP. It
is explicitly **not** a production worker CLI or service acceptance test.
An initial assertion incorrectly required overview polling to observe every
intermediate status. The existing contract explicitly allows coalescing until
the next heartbeat; subsequent checks must instead require all explicit states
in the retained activity feed, plus the final correct overview. This was a
probe expectation correction, not an implementation change or hidden success.
The post-fix component run passed: **1 test in 9.889s**, actual hc 0.1.18 →
`Collector.run` → atomic metadata → owner HTTP. It observed two sessions,
working/blocked/done activity, explicit unknown overview status, owner 200, legacy
403, safe capability flags, clean component stop/offline retention, and legacy
device-route 200. Scratch core stop was confirmed. The real worker CLI flag remains
false: production identity/service startup is still a separate gate. See
[evidence](evidence/agent-hub-postfix/real-core-component.json).

Probe source and uniquely preserved attempt evidence:
`$TMPDIR/nodus-real-backend-probe/` (temporary/prunable, not a deployed artifact).

## Parent post-fix checks

- Full backend: **143 tests**, 45.457s, `OK`.
- ResourceWarning-strict Hub tests: **34 tests**, 15.919s, `OK`.
- Installer fixtures: **7 tests**, 0.137s, `OK`.
- Isolated real-core component: **1 test**, 9.889s, `OK`, no provider calls.
- Existing Node/TypeScript sources are unchanged from the earlier passing checks.
- Detailed [machine-readable results](evidence/agent-hub-postfix/parent-regressions.json).

## Live baseline rechecked during review

- Original checkout: clean, `main` at `5cec2dc0ccef27cf7886af652e841beb1063c0a0`.
- Selected web release remains **1.1.3-motion.1**.
- API and gateway health: both HTTP 200, `{"apiVersion":1}`.
- Current services: API PID **1120**, gateway PID **1121**, both active since
  **2026-11-08 06:30:35 PST**, before this backend work. Historical phase-0 PIDs
  1182/1183 are from a previous run and must not be presented as current.
- Installed `api.py`, `owner_accounts.py`, `http_security.py`, `legacy_v4.py`, and
  `terminal_gateway.py` all hash-identical to the untouched original checkout.
- Full installed web asset-manifest equivalence remains unverified because the
  release directory is not readable by the normal account.

## Release gates remain separate

Dedicated identity/core provisioning, actual service sandbox and resource limits,
production setup/rollback, Windows/phone continuity, provider-backed cooperation,
and any future approved UI remain unexecuted. The read-only activity feed does
not authorize external notifications or quick-control actions.
