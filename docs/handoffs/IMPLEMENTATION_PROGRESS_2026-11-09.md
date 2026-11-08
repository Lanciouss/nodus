# Implementation progress — 2026-11-09

This is the current continuation of [the complete context](CONTINUATION_2026-11-08_CODEX.md).
The owner explicitly directed this engineer to finish the work and keep the handoff
as a recovery guide, not a stopping point. Work continues through milestones.

## Scope renewed by the owner

- On November 9 the owner explicitly authorized building the new feature UI.
  Preserve existing Nodus design, review each design in the running browser, and
  implement an additive Agent Hub. The previously rejected redesign stays rejected.
- The owner also reported excessive desktop popup height in Connect Controller;
  fix desktop sizing while preserving the phone sheet/keyboard behavior.
- The browser was unpaired. Existing controller owner-account status was false.
  Owner was given the actual private HTTPS app address and local pairing/account
  creation steps; credentials/codes are entered only by the owner in Nodus.
- Approved: `jsonschema==4.26.0` for CI tests and a read-only independent reviewer.
- Production deployment/provisioning, provider inference, real power commands,
  route changes, account credential entry by an agent and merging remain separate.

## Backend lifecycle completed in source

Implemented the prior `Lifecycle.run` stub. The standalone pinned-bundle tool now
supports plan/check, repeatable file staging, repair, worker-only disable,
rollback and removal. Atomic writes, protected original code/journal, fixed
payload/path allowlists, descriptor-relative no-follow access, size/mode/UID/link
checks and a nonblocking exclusive operation lock bound every write. Unknown
operator edits are refused. No configs, owner state, web assets or Herdr data are
read into backups. No recursive deletion or automatic API/core/agent activation.

Actual code staging/restoration requires the API and optional worker already
inactive; it only checks, never stops those services to satisfy staging. Disable
can stop only the exact optional worker. API activation remains an explicitly
approved operator step. See [the operations runbook](../agent-hub-operations.md).

The fixture's original API is pinned to reviewed baseline commit `5cec2dc` rather
than drifting HEAD. The package now includes the standalone installer.

## Independent review and corrected findings

The owner approved a fresh read-only reviewer. Final review **accepted the
default-disabled backend source and isolated staging lifecycle**, not production.
It found two P2 recoverability bugs, independently reproduced and then re-reviewed:

1. Reserved version `current` collided with the regular selector file and stranded
   partial staging. Both package and installer now reject that name without writes,
   case-insensitively. Added real regression fixtures.
2. Missing installed API could not be repaired/restored despite a valid backup.
   It is now recoverable only with the exact active installing/staged journal and
   protected original baseline backup. Unknown bytes, missing/corrupt backups and
   absent/rolled-back/malformed journals remain refused. Reviewer independently
   exercised 24 such combinations without unintended writes.

Self-review also reproduced/fixed disable bypassing the lifecycle lock. Failed-
before/passed-after regression now covers both disable and rollback contention.

Reviewer scope included lifecycle/package code/tests, inherited owner API routes,
snapshot protection, worker identity/signal behavior, service unit and CI. No
remaining must-fix found. Reviewer made no edits, provider calls, production/core
access or service/power actions. This does not certify third-party Herdr itself.

## Fresh checks

- Post-review full backend: **161 tests, 46.807s, OK**.
- Strict lifecycle: **15 tests, 1.581s, OK**; package: **3 tests, 0.197s, OK**.
- Earlier unchanged UI baseline: 63 Node tests, TypeScript, seven original installer
  fixtures and the isolated real-core component proof pass. These are overlapping
  scoped results, not disjoint totals or complete product acceptance.
- Local environment remains Python 3.11.16/aiohttp 3.14.3; actual Python 3.12 /
  aiohttp 3.14.5 parity is delegated to the new test-only CI workflow and is pending
  execution at this checkpoint. jsonschema 4.26.0 was already installed locally.
- CI uses approved pinned dependencies, read-only repo token, pinned actions,
  full history for the fixed baseline fixture, and private TMPDIR. It has no
  deployment, release publishing, inference or live test step. Existing release
  workflow gets only the needed dependency/history/private-fixture setup changes.

## Current work and remaining gates

Continue implementing desktop popup sizing and the additive Agent Hub UI based on
the deployed navigation-motion source (1.1.3-motion.1), not an older static rebuild.
Use existing primitives/themes, explicit statuses/unknown identity, bounded activity,
owner-only focused polling, reset/deduplication and clean account/route cleanup.
Do not implement unsupported mutation buttons, deep links, terminal scraping,
external private notifications or dropped ChatGPT streaming.

Update this report as actual UI, CI, performance and package verification lands.
Finalize a concrete optional deployment candidate before asking for host changes.
Dedicated production identity/core, actual service limits, live setup/rollback,
Windows same-session continuity, phone testing and any new inference remain
unexecuted acceptance gates. Keep original host core/recovered shell and production
device services intact. Do not end work solely because context was saved.
