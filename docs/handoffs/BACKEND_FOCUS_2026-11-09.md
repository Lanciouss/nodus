# Backend-only continuation — 2026-11-09

**Ready to stop: backend source accepted, published and remotely verified; frontend handoff complete. Not deployed.**

## Scope and handoff

The owner directed this coordinator to focus only on backend work, then requested
an explicit ready-to-stop notice and handoff to the separate frontend agent.
Start frontend integration from
[FRONTEND_BACKEND_CONTRACT_2026-11-09.md](FRONTEND_BACKEND_CONTRACT_2026-11-09.md).
It specifies routes, exact payloads, time units, auth/conflict behavior, invalidation,
acceptance cases and unavailable capabilities. Do not treat existing local UI
drafts as approved design or deploy them with this backend change.

Worktree: `/home/your-user/hermes-workspace/nodus-ai-connections`.
Branch: `work/ai-connections-2026-11-09`.
Original base: `42ef0c51f80f4d1786d4c056ff0e4df95a65224a`.
Implementation parent: `ee236848e51926fecc299b347abcb3ef5c3da03a`.
Accepted backend source: `371015ec745a82d95dfde2b00bc9f661b49cc761`.
The subsequent handoff-finalization commit changes documentation/evidence only.
No UI edits, production deployment, provider inference, runtime credentials,
transcript reads, machine commands, notifications or private-route changes.

## Implemented backend

### Compatibility and consent

Owner-only `/v1/ai-connections`, default-disabled without explicit server injection.
Listing never probes. Explicit check sends only fixed `runtime.describe` against
a strictly validated literal-loopback Hermes gateway, projects bounded metadata,
and never calls a transcript/reply/action RPC. A 2.25-second caller deadline covers
ticket lookup and probing. One worker per registry; timeouts retain its slot until
exit, discard late results, and do not initiate a probe after late ticket lookup.

Durable future-only per-owner/controller/device/installation consent is OFF by
default. CAS revisions and bounded tombstones prevent stale grants. A fingerprint
of complete device plus monotonic workspace revision prevents delete/recreate
resurrection, even without an intervening inventory read. **Any workspace edit,
including appearance, invalidates consent conservatively.** Legacy entries without
a fingerprint become OFF at a newer revision. Consent responses are staged and
committed once after validation; failed requests/projections write nothing and
failed saves restore memory. Unrelated stale registrations do not block revoke.
Capability expiry is recoverable 409, not logout. `captureActive` remains false.

[Detailed connection API](../ai-connections-api.md).

### Durable manual review queue

Owner-only list/create/cancel/acknowledge routes under `/v1/ai-review-queue`.
Required create fields: `id`, `deviceId`, `deviceRevision`, `workspaceRevision`,
`dueAt`, `prompt`. The observed workspace revision must still match after body I/O.
Epoch milliseconds, safe integer bounds, prompt bounds, exact idempotent retries,
terminal-state conflicts, fresh-state durability and atomic-save failure are tested.
Strict original request targets and ASCII-decimal Content-Length are enforced;
private unsupported methods pass through owner guards. Central logging sanitizes
query markers even on early parser/receive failures.

Any workspace edit invalidates pending records. 128 records include closed and
retired-owner tombstones; no automatic expiry, GC or delete endpoint. Older local
draft records without workspaceRevision fail closed (503), not migrated. No such
draft was deployed. This is a manual review inbox, **not inference scheduling,
agent execution, provider reset detection or phone notification delivery**.

### Packaging and rollback

Backend-only packaging requires no Node/Expo/web export and ships exactly the
11 API runtime modules. No frontend payloads, worker provisioning, recording or
connection configuration is included. Existing-controller prerequisites remain.

Install/rollback fixtures preserve web selection, unit enablement and private
state. Unknown/tampered files and malformed manifests fail closed. New modules
may be absent before upgrade and are removed on rollback. Historical exact
five-module full releases/backups remain supported. Rollback verifies all backup
contents and all affected destination chains/leaves before any writes, deletion
or session retirement. Manual rollback holds the same validated exclusive lock as
installation; automatic rollback uses its already-held lock.

## Verification

Final parent run:

| Check | Actual result |
|---|---|
| Full backend discovery | 234 tests, 72.104 seconds, passed |
| Python installer/package discovery | 48 tests, 3.823 seconds, passed |
| Final scoped queue tests after EOF-whitespace cleanup | 30 tests, 13.086 seconds, passed |
| Extracted-archive integration | 11 runtime imports, 19 actual HTTP requests, passed |
| Backend-only frontend payloads | Zero |
| Scoped added-line static scan | No credential/shell/eval/pickle/formatted-SQL matches |
| `git diff --check` | Passed |
| Frozen UI and installed backend hashes | Unchanged |
| Service identities, private routes, both health responses | Unchanged |

All application interactions used disposable controller state and synthetic
compatibility metadata. No real gateway or provider calls. Fixture installer
messages are not host installations. Resource warnings are errors; inherited
aiohttp AppKey/deprecation warnings remain. Tests alone do not replace review.

Commands (same dependency-matched interpreter used for package smoke):

```sh
umask 0022
PYTHON=/home/your-user/.hermes/cache/scratch/nodus-real-app-venv/bin/python
PYTHONDONTWRITEBYTECODE=1 "$PYTHON" -W error::ResourceWarning \
  -m unittest discover -s backend -p 'test*.py' -b -q
PYTHONDONTWRITEBYTECODE=1 "$PYTHON" -W error::ResourceWarning \
  -m unittest discover -s tests -p 'test*.py' -b -q
```

Sanitized proof and runtime-module hashes:
[evidence/backend-focus/verification.json](evidence/backend-focus/verification.json).
Detailed private-route baseline stays outside the repository; only boolean
preservation results are published.

Artifact: `nodus-backend-1.1.3-backend.3-linux.tar.gz`, under
`/home/your-user/hermes-workspace/artifacts/nodus-backend/`.
SHA-256: `21755b32553c0491a9817ad19f6ad6940094166a73336158858e3a2f61fa1207`.
This is a built source artifact, not an approved production installation.

## Independent-review closure

Initial reviewers reproduced consent resurrection/premature writes, stale initial
queue rebinding, framing/target/dispatch weaknesses, and unsafe/unserialized
rollback. The coordinator reran the original probes. Each fix was implemented with
failed-before/passed-after regressions; parent combined checks above pass.
Consent, queue and rollback re-reviews accepted all fixes without remaining
findings. The final early-parser fix suppresses private request text before
inherited error logging and response generation, even before self.path exists.
Its reviewer reproduced the old leak with the inherited handler restored only
in a disposable fixture, then passed 24 adversarial cases and normal-route
controls with the fix. The coordinator reran the three parser/control tests:
all passed. [Review evidence](evidence/backend-focus/reviews.json).
The final candidate matches the verified artifact's module and installer hashes.
Only redundant EOF whitespace in two test files changed after acceptance; their
combined 30-test suite passed before committing. No reviewed runtime logic changed.

## Product limits and production gates

This is **not a complete multi-tool conversation backend**. No live connector
provisioning, conversation discovery/read, capture, replies, images, approvals,
Claude/Codex adapter or cross-device collection is implemented. The inspected
Hermes source lacks the documented passive transcript capability; a running
service version was not verified. Do not silently upgrade it or use a broad
runtime/private-profile credential to bypass that gap.

Dedicated least-privilege provisioning, a supported runtime, real conversation
acceptance and production installation remain separately authorized tasks. The
installed Nodus app, phone build, services and private routes were not changed.

## Verified publication

The 24-file accepted source commit was pushed only to
`work/ai-connections-2026-11-09`. Its exact remote ref and all committed contents
were read back. The frontend contract, review evidence and API module also matched
GitHub API reads at the exact source revision. `main` remained at
`5cec2dc0ccef27cf7886af652e841beb1063c0a0`; no merge, force-push, tag or deployment.
Unrelated staged frontend entries and frozen UI file hashes were preserved.

Git's configured helper pointed to a pruned scratch binary; an invocation-local
override used the existing durable `/home/your-user/.local/bin/gh` without exposing
credentials or changing global configuration. The final handoff is the entry point
linked above; the coordinator's implementation work is complete for this scope.
