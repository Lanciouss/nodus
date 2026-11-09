# Implementation progress — 2026-11-09

> Later owner correction and current increment:
> [Unified AI workspace](UNIFIED_AI_WORKSPACE_2026-11-09.md).
> Nodus is the combined interface for independent tool sources, not a secondary
> Herdr monitor. A global AI tab is now explicitly requested. Historical four-tab,
> Herdr-primary and unanswered-target statements below are superseded.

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

## November 9 UI implementation and owner refinements

The earlier “UI in progress / CI pending” paragraphs above are historical.
The accepted backend CI run is
https://github.com/Lanciouss/nodus/actions/runs/42497990813 (completed/success).
It exercised the actual Python 3.12/aiohttp 3.14.5 CI environment. It predates the
new frontend matrix job; do not relabel it as a frontend CI pass.

Current writable checkout:
`/home/your-user/Projects/nodus-popup-sizing-2026-11-09`, branch
`feature/agent-hub-ui-2026-11-09`, based on `edc4453` after restoring the deployed
motion source in `57a66df`. The reviewed backend is included. The backend-only
review tree and historical dirty trees remain separate and untouched.

Owner's latest decisions:

- AI stats is a third device-card action. Change the selected card in place;
  keep the diagram and four global navigation tabs. No new global Agent tab.
- Questions/images and prompt scheduling were requested. Auto-confirm is limited
  to explicit low-risk allowlists; commands, file writes and external actions
  always require review. Scheduled prompts require review, not auto-submission.
- Current adapter supplies only metadata. Questions/images/approvals/reset-time
  detection are explicitly unavailable in UI, not faked from terminal text.
- Reminders are local review aids, not a durable server scheduler or a claim of
  cross-client/background delivery. See `docs/agent-hub-ui.md` for exact limits.
- Compact Account back arrow in header, no full-width return button or oversized
  Account button morph. Keep the established animations on other flows.
- Desktop dialogs should size to content; retain phone sheet/keyboard behavior.
  Remove redundant logos and show relevant notification-mode content only.

Implemented optional UI behind default-off `EXPO_PUBLIC_AGENT_HUB=1`:

- New bounded/typed GET client and focused visible polling hook; timeout, backoff,
  origin binding, abort/cleanup, generation reconciliation, reset/deduplication,
  and no private-data persistence. Original API/auth calls remain unchanged.
- In-place card summary and details for counts, lifecycle, reported statuses,
  filters and recent activity; initial lists capped at eight, explicit expansion.
  No snapshot means “No observation”, not fabricated zero counters. Unknown and
  reported done remain distinct from verified success. No remote-device mapping
  is invented: an unlinked laptop cannot display the controller's sessions.
- Browser-local reminder validation/storage/review/copy/mark-reviewed and explicit
  removal confirmation. Sixteen reminders, 4,000 characters each; real local
  date validation refuses calendar rollovers. No inference or task execution.
- Responsive shared dialogs, mode-specific Notifications, one desktop sidebar
  logo, Account body logo removed, minimum 48px Account back target, disabled
  while submitting, standard page entry instead of the Account morph overlay.

## UI independent review and actual checks

The owner's authorized read-only reviewer accepted the optional read-only web
data/UI and local reminders, not production/native/conversation features. Two
findings were fixed and independently re-reviewed:

1. API identity, local controller profile ID and managed target ID had been
   compared as one namespace, incorrectly preventing normal polling. Origin-bound
   owner matching now permits these distinct IDs; realistic regression added.
2. First transient error after identity change could relabel old data as current.
   Last-known retention now requires the same identity; auth failures clear data.

Obsolete polling attempts cannot schedule another timer; raw malformed JSON
fragments are never displayed. Reviewer independently passed eight UI tests,
seven mocked transport cases and eight mocked lifecycle cases, plus TypeScript.
No network, credentials, provider/core/service access or writes by reviewer.

Parent checks:

- 71 Node tests pass (63 existing + eight new; overlapping scoped runs).
- TypeScript passes and scoped ESLint has zero errors/warnings.
- Offline Expo web export/typecheck with flag on: `ui-candidate-4`, 16 routes,
  main bundle 2.6MB reported by Expo, xterm still separate. No network/credentials
  mounted; existing locked dependencies read-only. No new UI dependency.
- Earlier default-off export/typecheck passed; the added test-only CI matrix now
  builds both flags from the final revision. Its result must be checked after push.
- First local build failed due to the sandbox dependency mount layout; corrected
  the helper. One old terminal test stub lacked the restored motion hook; fixed
  the stub only, preserving its terminal cleanup assertions.
- Browser geometry checked at 375/768/1024/1440px: no root horizontal overflow,
  dialogs/footers within viewport. Full desktop pairing form 600×618px at 900px
  height; phone remains a bounded sheet. Card action/summary both 150px high with
  identical map bounds at 375px. Prior screenshot scaling/locator races were probe
  limitations; rechecked using current accessibility controls and final bundle hash.
- Browser exercised unavailable/unconfigured/incompatible/offline, empty,
  unauthorized, module unavailable, malformed and truncated synthetic states;
  all fourteen wire scenarios parse in tests. Final no-observation UI rechecked
  separately: no counters displayed. No production data was used.
- Reminder empty submission shows validation; save/review/mark-reviewed works with
  harmless text and never sends a prompt. Notification mode changes tested on the
  fixture only; no real test alert/publisher was invoked.
- Account back returns to Settings, no full-width back button or Account morph;
  original terminal/selection/motion regressions pass. No physical phone, Windows,
  real host power, inference or live collector tests are implied.

Local evidence/artifacts:
`/home/your-user/Storage/Documents/PowerControl/agent-hub-2026-11-08/` contains
`ui-candidate-4/export`, earlier default-off export, `ui-evidence/` (synthetic
screenshots/geometry/state checks), and the new backend `agent-hub-v1a-rc2`.
RC2 manifest SHA-256:
`ad54331b480a764d86965697e4ac20ce6bb7b0c696a831ee7c9d38bbba5d2c96`.
RC1 is obsolete; no bundle has been applied to production.

Loopback synthetic preview: `http://127.0.0.1:8099/__preview__`. It runs as a
temporary local user unit `nodus-ui-fixture-preview.service` with a two-hour
limit, because shell-owned previews were terminated between tool turns. It is
not a DebianServer service. Stop only this fixture with
`systemctl --user stop nodus-ui-fixture-preview.service` when no longer needed.
It has no Herdr/SSH/power/publisher connection. Its generated auth state is memory
only and disposable; use Enter preview after a fixture restart, never real codes.

## Precise next steps and boundaries

1. Finish the final candidate browser checks and save synthetic proof captures.
2. Commit this scoped UI/context work and publish onto the existing sanitized
   `work/agent-hub-contract-2026-11-08` GitHub branch using its current leased head
   `0564e4823d4c766937222992eaa73f37488a8285`. Preserve remote-only archival files.
   Read back ref/file hashes and record the actual published revision. Never push
   this worktree blindly to its Debian checkpoint origin or merge/release main.
3. Check the new backend + frontend feature-on/off CI jobs. Test-only workflow
   has no deployment/publishing step and reuses existing locked UI dependencies.
4. Actual Hub production provisioning/deployment still requires the dedicated
   least-privilege identity/core and explicit approval in the operations runbook.
   No migration, owner creation, credential entry or service activation by agent.
5. The newly requested conversation features need a separately reviewed narrow
   structured connector. Do not call the placeholders a working question/image
   inbox or automatic limit-aware scheduler. Preserve the owner's review-first
   and low-risk-only policies; confirm supported upstream identity/usage events
   and bounded attachments before implementing any execution path.

Continue work through checkpoints; saving this guide is not project completion.

## Final UI source checkpoint

Verified GitHub source revision:
`831ebe4a79d48e95123e40b0b7bd8d745e89f6d7` on
`work/agent-hub-contract-2026-11-08`. Ref, Git tree/blob hashes and important
file content were read back. Local source HEAD is `6606abc`; local/remote commit
histories intentionally differ because publication preserves remote archives.
The final source CI run
https://github.com/Lanciouss/nodus/actions/runs/42543865284 completed all three jobs
successfully: backend, frontend with Hub off, frontend with Hub on. The earlier
full candidate run 42542917457 also passed; do not confuse the revisions.

Final presentational corrections after the initial candidate:

- Card rows and popup tabs commit state immediately and use local content entry,
  not full-page snapshots. The existing Account/route motion outside this scope
  stays intact. Browser confirmed no global snapshot flag during the card switch.
- The phone screenshot exposed an overlapping third summary metric. The compact
  row now shows Working/Attention only; Unknown stays in full stats. Normal button
  text size is preserved with narrower padding. Final 375px label bounds have
  clear separation; action and summary cards remain 150px high.
- No snapshot means no numeric inventory. Missing observations cannot look like
  zero activity. Session/activity expansion starts at eight items.
- Scope checks remain 71 tests, clean lint, TypeScript and offline export.
  `ui-candidate-6/export` is the final local export, entry fingerprint
  `entry-23e9dbbd1836b7998b59770431940579.js`.
- A 12-step keyboard Tab walk stayed inside the popup; Escape closed it and
  restored the opener. Account back returned to Settings without a morph overlay.
  Normal/ntfy/Off fixture choices expose only relevant controls; Off hides test
  and permission actions. Browser app Reduce Motion preference was exercised.
- Actual route-leave sample: 34.352 seconds, overview count 56→56, events 55→55.
  This proves no extra Hub HTTP requests in that sample, not a CPU/FPS benchmark.
- Browser automation must wait for the existing launch intro to finish after a
  full document reload. Earlier fast probes clicked through its intentional
  pointer block. Explicitly reload after switching export roots and verify the
  entry fingerprint; some redirected fixture navigations retained an older page.

Final preview is now `http://127.0.0.1:8100/__preview__`, served from candidate 6 by
temporary local `nodus-ui-fixture-preview-final.service` (two-hour maximum).
The earlier 8099 fixture unit was stopped. Stop only the final fixture unit with
`systemctl --user stop nodus-ui-fixture-preview-final.service` after review.
No Debian service was restarted. Actual sanitized UI screenshots are included in
`docs/images/agent-stats-preview.png` and `docs/images/account-setup-preview.png`.
Additional geometry/state/focus/request-count evidence remains in the local
`ui-evidence` directory described above. The tracked UI guide links the images.

Scoped design delivery gate:

- Hard gate PASS: 375/768/1024/1440 geometry without root overflow, final compact
  labels separated, named reachable controls, loading/error/empty states and
  keyboard focus containment. Existing token contrast tests cover all five themes.
- Purpose gate PASS: existing palette/type/waves preserved; no new decoration or
  invented data. Local motion communicates a card/tab change without moving map.
- Liveliness PASS: energy 1 / rhythm 1 / motion 2, inferred from the owner's calm
  premium design. Existing ambient identity and restrained feedback retained.
- Craft PASS within scope: checked UI/build/tests/review/CI and explicit missing
  capabilities. Physical iPhone, Windows, axe scan, enlarged-text matrix, full
  real-host resource soak and new live integration were not run and are not passes.

Conversation investigation is recorded in
`CONVERSATION_CONNECTOR_RESEARCH_2026-11-09.md`. Current official Hermes docs support
canonical controls and images, but the installed 0.21.0 source does not expose all
current routes. No installed package/config/agent was changed, no credentials were
read and no inference was run. Initial agent-target question remains unanswered
at this checkpoint; do not manufacture approval or claim the connector is working.
Next implementation is the structured connector after target/version/mapping
selection, keeping review-first scheduling and deny-by-default approvals. Actual
production identity/deployment and real phone/Windows acceptance remain gated.
