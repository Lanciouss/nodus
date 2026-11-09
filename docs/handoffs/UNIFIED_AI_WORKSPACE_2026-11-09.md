# Unified AI workspace, November 9

This records the owner's latest correction and supersedes historical
Herdr-primary/secondary-monitor/four-global-tab restrictions. Preserve the
working app, existing device map, dark themes, motion and power/terminal flows.

## Product decisions confirmed by the owner

- Nodus replaces switching between Hermes, Claude, Codex and terminal monitoring
  interfaces. The intended destination includes their conversations and supported
  questions/replies/images, selected by device, inside Nodus.
- Herdr is one main source and collaboration integration. It is not a source of
  truth for every tool and not a required wrapper for all agents. Reuse its native
  agent-to-agent facilities where applicable rather than inventing a message bus.
- Add a separate global AI tab above Settings. Keep the device-card AI stats
  action and stable topology/card placement; reduce Working/Attention clutter.
- Detect tool activity where supported. **Do not record full messages or images
  by default.** Enabling capture requires explicit permission for each tool on
  each device, including automatically detected Claude instances.
- Auto-confirm only explicitly allowlisted low-risk requests. Always review shell
  commands, file changes and external actions. Scheduled prompts notify for review
  first; no automatic inference or inferred usage reset.
- A Windows node can remain as a dual-boot representation. The Windows node in
  the isolated preview is synthetic data, not a discovered real machine.

## UI source increment

New `/ai` route and workspace: device picker scoped to selected controller,
Conversations / Attention / Tools, supported Herdr session metadata, exact missing
conversation/recording states, owner/auth/origin/offline/retry states, local review
reminder access, existing SSH terminal access. Five global tabs when the existing
feature flag is enabled, four otherwise. Direct `/ai` with flag off explains the
disabled feature without polling. Existing metadata bounds/auth remain unchanged.

The compact device summary is one text line plus minimal back/info actions. It
does not navigate the page or move the map. New inner views use the existing local
content entry and reduced-motion behavior; no dependency or redesign was added.

**This increment is not a functioning multi-tool conversation integration.** It
does not claim discovery, capture consent storage, replies, images, usage detection,
server scheduling or cross-device collection. Source completion and acceptance
evidence are recorded below as they become available. No production deployment.

## Required connector contract for the next source increment

1. Scope identities to owner + controller + device + connector installation +
   native session/run generation. Local profile IDs, managed target IDs, Core
   terminal addresses and API-run IDs are not interchangeable. Explicitly map
   provenance before attributing remote activity to a laptop.
2. Independently advertised capabilities: activity detection, conversation read,
   text/image input/output, question/approval response, runtime control, usage and
   reset timing, collaboration. Never infer one capability from another.
3. Activity detection projects only safe allowlisted metadata. No arbitrary
   private profile/transcript scan, terminal scraping, prompt/argv retention or
   raw Core socket access by the browser. A generic observed process is not a
   Claude/Codex/Hermes chat. Apps without a supported interface remain unavailable.
4. Capture permission is server-enforced per owner/device/tool, default off,
   separately reviewable/revocable. Explain message/image scope, destination,
   retention and future-versus-existing capture before enabling. UI preferences
   alone cannot authorize collection. Revocation stops future capture; any policy
   for deleting retained content must be explicit rather than implied.
5. Keep activity-only and captured conversations visibly distinct. A tool that is
   installed, detected, disconnected, unsupported, permission-pending or connected
   is not interchangeable. Disconnected/stale observations remain last known.
6. Avoid duplicate sessions when Herdr hosts a recognized tool. Link observations
   only through explicit identity provenance, not titles, matching text or guessed
   names. Preserve the same existing run; never launch a new agent as a reply.
7. Questions/approvals need native current request identity, generation, expiry,
   exact action scope and advertised permissions. Reauthorize after upstream I/O;
   refuse replay, stale replies, rebinds and unsupported decisions. No broad or
   permanent approval UI hidden behind an innocent confirmation.
8. Images require scoped attachment identities, MIME/signature/dimension/size
   limits, retention and explicit destination; no arbitrary remote URL or local
   filesystem fetch from a browser-supplied path. Provider credentials stay server
   side and are not needed for fixture-only source work.
9. Bounded durable review scheduling is separate from local reminders. Provider
   reset timing is Unknown without a trusted signal. Notifications and provider
   execution require their own authorization and deduplication.

## Verification / resume

Worktree: `feature/agent-hub-ui-2026-11-09`, based on `0d297ff` in the
`nodus-popup-sizing-2026-11-09` checkout. Remote source context lives on
`work/agent-hub-contract-2026-11-08`; do not merge or deploy it implicitly.
Source commit locally: `3ef5a2f`; published source:
`e824ec92dd63db36de2666000d3fd49615f30b9b`. All 12 source/CI/test Git blob hashes
were compared with the remote tree before the leased branch update, and the exact
remote ref was read back. Main and production remain untouched. Source CI:
https://github.com/Lanciouss/nodus/actions/runs/42585908979.
Final readback: backend, frontend (0) and frontend (1) all completed successfully.
Handoff publication before this final CI note:
`20efa5a04b669c8a0c93bd000dc367045f84d431`.

Actual verification:

- 76 frontend tests pass, including five new isolation/access/capability tests.
  New tests cover a requested laptop, a foreign-profile ID, removed/malformed ID,
  disabled feature, absent/revoked owner, tool disclosures and unanswered questions.
- Isolated enabled and default-off Expo exports plus TypeScript pass with existing
  matching-lockfile dependencies. Final enabled entry is
  `entry-b7244274935a6c7c0407f869f9ad539d.js`. Scoped ESLint and diff checks pass.
- Browser geometry at 375/768/1024/1440 has no root horizontal overflow. New
  choices are >=48px high; phone AI nav target is 66.6 by 54px. Existing token tests
  retain all five themes' 4.5:1 body/error/action contrast.
- Verified picker switches to laptop without inheriting controller sessions;
  Conversations/Attention/Tools, all tool details, existing terminal review route,
  Escape closing and restoring focus to Claude, and keyboard focus cycling inside
  its dialog. Herdr now opens statistics directly without an intermediate dialog.
- At 375px the device summary and actions are both 150px high at y=578; no map/card
  movement from toggling the summary. Compact line and back/info targets checked.
- User-authorized independent read-only reviewer accepted the navigation/metadata
  source, with 16 targeted tests and eight mocked scenarios. Reviewer explicitly
  did not accept nonexistent conversation/detection/capture capabilities. Parent
  completed the TypeScript/browser checks the reviewer could not run.
- No backend changes, live Core, provider calls, production service changes,
  machine commands, new package installs or real chat access. Native iPhone,
  Windows and actual connector consent/replies remain unverified/unimplemented.

Preview: `http://127.0.0.1:8102/__preview__`, synthetic only. Temporary user unit
`nodus-ui-ai-preview-clean.service`, runtime capped to two hours; safe to restart
only this fixture with `scripts/preview-agent-hub.py` and the final isolated export.
Earlier 8101 browser loaded an older entry despite a server rebuild; its last
Herdr-detail observation was discarded. A fresh origin's bundle fingerprint and
direct-statistics flow were verified. Do not assume a browser restart loaded new
source without checking the entry fingerprint.

Source UX gate: Hard PASS for scoped measured overflow/targets/keyboard/states;
Purpose PASS for inherited themes/type/waves and source-backed fixture data;
Liveliness PASS energy 1/rhythm 1/motion 2 using established local entry and dock
motion; Craft PASS for built/tested/reviewed optional monitoring UI with explicit
missing capabilities. This is not a readiness verdict for the complete requested
unified conversation system. Phone, platform coverage and real integrations are
not passed from browser fixtures.

Next: implement and verify one
version-pinned connector boundary with synthetic events and server-enforced
per-tool/device consent. Inspect supported APIs first; prior Hermes research is
not proof that its API can attach to an arbitrary existing CLI run. Do not run
host `hc schema` (it autostarts Core); use the existing disposable isolation.
Provider inference, live capture, production provisioning and deployment remain
separate gates. The user's product ambition does not remove those boundaries.
