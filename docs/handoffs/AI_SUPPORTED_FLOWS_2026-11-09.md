# Supported AI frontend integration — 2026-11-09

The owner approved integrating the accepted backend into the **existing Nodus
interface**. Source and fixture acceptance are complete. **Not deployed, merged,
released or installed on a phone.** This is not a complete conversation backend.

## Resume and source

- Published source: [`cb318f2a318f7822fd6258e239193a9e1c77f0af`](https://github.com/Lanciouss/nodus/commit/cb318f2a318f7822fd6258e239193a9e1c77f0af).
  All 26 changed file blobs matched the remote tree; exact branch ref, this
  handoff and the scoped request hook were independently read back. `main`
  remains `5cec2dc0ccef27cf7886af652e841beb1063c0a0`.
  [Source CI](https://github.com/Lanciouss/nodus/actions/runs/42645481674) passed
  all three jobs: backend, frontend (0) and frontend (1). This subsequent
  publication-record update changes documentation/evidence only.
- GitHub working branch: `work/ai-supported-flows-2026-11-09`, based on the
  accepted backend/handoff `bb1443d93a42676d4c1c43e3bdd5a7ad844399d0`.
- Local worktree: `/home/your-user/Projects/nodus-ai-supported-flows-2026-11-09`,
  branch `feature/ai-supported-flows-2026-11-09`.
- Local commits: `5886ffa` imports accepted backend bytes/contract, `fb1c3b1`
  adds the bounded client, `9d77766` guards async lifecycle, `7dd34fb` integrates
  the UI. Local and published histories differ intentionally. Local origin is
  the Debian checkpoint, **not GitHub**; do not blindly push it or reset old trees.
- Read `FRONTEND_BACKEND_CONTRACT_2026-11-09.md` for exact schemas and limits.
  `UI_BASELINE_2026-11-09.md` identifies the existing deployed UI and build-11
  native shell. Keep them; neither rejected AI composition is an approved redesign.

## Implemented

`src/app/ai.tsx` now opens `ai-controls-workspace.tsx`. The optional global AI
destination remains behind `EXPO_PUBLIC_AGENT_HUB=1`, default off. Existing
shell/sidebar/dock, topology, anchored card, power controls, schedules, terminal
guard/lifetime, auth, notifications, themes and native sources are unchanged.

- Compact OS-logo device chooser and Activity / Connections / Reviews views.
  Shared Geist, material fills, subtle borders, buttons and animated sheets.
  Tool marks retain their real application colors; provenance is under
  `assets/ai-tools/README.md` and the prototype's logo-source manifest.
- Activity reuses the owner-bound Herdr metadata panel and existing SSH route.
  It does not label generic sessions as chats or identify their AI tools.
- Connections show configured Hermes registrations for the selected device only,
  explicit compatibility check, future-only message permission review/save and
  offline revocation. No automatic checks on inventory reads. Images remain
  unavailable. Saved permission is always distinguished from active capture.
- Reviews use real controller routes for list/create/cancel/acknowledge. They
  persist on the controller rather than browser localStorage. No automatic import
  of the old browser-local reminders. Due state updates on bounded reads; marking
  reviewed never submits a prompt or authorizes execution.
- Loading/empty/offline/unconfigured/owner-required/error/conflict/success states;
  busy controls, unsaved-draft confirmation, draft-preserving recovery, explicit
  cancellation consequence and returned focus when a closed review row disappears.
- New permission/editor sheets remain mounted through their existing exit motion.
  Existing reduced-motion behavior is reused; no animation library was added.

## Data and security behavior

`src/data/ai-control.ts` validates version, controller identity, bounded counts,
unique IDs, supported capabilities and Unicode code-point limits. Transport uses
same-origin owner authentication, exact JSON routes, no-store, redirect rejection,
abort signals and bounded streaming bodies. Queue reads allow 6.5 MB because
Python ASCII escaping can require 12 bytes per non-BMP code point for 128 legal
4,000-code-point records; individual responses stay at 64 KiB. Errors do not echo
private server text; empty/HTML 401/403 responses still revoke the AI projection.

`use-ai-control.ts` scopes observations/callbacks to owner token/controller,
selected device/revision and workspace revision. It polls only on the focused,
visible web route, at 15-second intervals with 10-second deadlines. Leaving,
identity changes, hidden pages and mutations abort/invalidate prior reads. Late
reads cannot restore data after owner denial. Mutations have a synchronous
single-flight guard; retained old-scope callbacks cannot submit requests.

Permission drafts retain the observed installation and consent revision. A
registration rebound to another device cannot be adopted by an open sheet.
Review drafts retain ID, device revision and caller-observed workspace revision.
Retries keep the same intent ID/body; 409 refreshes observations without repeating
or rebinding a mutation. 503 recovery is available inside the modal without
discarding drafts. Invalidated server records omit prompt text; no old prompt is
rendered from a separate client cache.

**Any saved workspace edit, including appearance, conservatively invalidates
consent and pending review records.** The UI explains this. Renewing a stale
draft requires an explicit review of the current destination and a new intent.
The 128-record queue cap includes closed/retired-owner records; cancellation does
not free storage. A full queue has a clear error, not an invented delete option.

## Verification

- Full Node suite: **94 passed**, including 18 new client/lifecycle/dialog tests.
- Focused backend suites: **66** `test_ai*.py` + **7** gateway-probe tests passed,
  with ResourceWarning treated as error. Accepted backend source was imported
  unchanged; its earlier full 234/48/19 results remain separately documented.
- TypeScript and scoped ESLint passed without warnings; diff check passed.
- Final isolated/offline Expo web exports passed with feature on and off.
  Enabled entry: `entry-2d931b6590d3e35caf78ddf8f90f334e.js`.
  Disabled entry: `entry-3c305c591f1880ac093238107a8bd0d7.js`.
- Independent read-only review accepted all fixes and independently reran the
  18 new tests, TypeScript and diff check. Reviewed findings/fixes include device
  rebind, revoked-auth late reads, retained callbacks, escaped Unicode size,
  simultaneous refresh/save failure, modal recovery and conflict feedback.
- Browser final-bundle checks at **375, 768, 1024, 1440px**: root scroll width
  equals viewport; visible controls meet 44px minimum; original tool images load.
  Keyboard focus stayed in the permission dialog, Escape returned to its trigger,
  unsaved editor Escape requested discard confirmation, and acknowledgment
  returned focus to the review list after the original row disappeared.
- Real controller HTTP routes in disposable state exercised compatibility,
  permission save/revoke while offline, review create/due/acknowledge, failed-save
  recovery, denied-owner clearing, unconfigured inventory, device isolation and
  appearance-change invalidation with stale prompt removal. Gateway compatibility
  was synthetic; no real gateway, provider, transcript, SSH or power calls.
- Obsidian responsive captures and a Midnight appearance/invalidation check used
  existing theme UI. This is scoped visual verification, not new physical-phone
  acceptance or a measured frame-rate/performance claim.

Reproduce frontend checks with the existing dependency tree (no installation):

```sh
NODE_PATH=/home/your-user/Projects/power-control/node_modules \
  /home/your-user/.local/share/fnm/node-versions/v24.21.0/installation/bin/node \
  --test --test-concurrency=1 tests/*.test.cjs
```

`scripts/check-agent-hub-ui.py NEW_OUTPUT --hub --node NODE --dependencies DEPS`
performs the offline isolated export and TypeScript check; omit `--hub` for off.
Build outputs/logs are outside Git under
`/home/your-user/Storage/Documents/PowerControl/ai-supported-flows-2026-11-09/`.
Sanitized screenshots and measurements: [evidence](evidence/ai-supported-flows/).
Busy/malformed/capacity/late-response conditions have deterministic unit coverage;
not every adversarial condition was manually repeated in the browser. Automated
axe and network-throttled vitals were not run (driver cannot inject/intercept);
do not claim either passed. Physical iPhone, Windows and real connector acceptance
remain untested. Existing terminal regression tests passed; no live shell opened.

## Preview / next steps / limits

Local-only final preview: `http://127.0.0.1:8106/__preview__`, temporary user unit
`nodus-ai-supported-verified-preview.service` (four-hour lifetime). It serves the
final enabled export using `scripts/preview-ai-controls.py`: actual ApiHandler and
temporary ApiState, synthetic devices and a content-free fake compatibility
probe. The entry page explicitly identifies the fixture. It has no real user
credentials or machine adapter. Closing the process loses its disposable state.
Stop only this owned fixture with `systemctl --user stop` if needed.

Source/browser acceptance is **not** approval to merge, deploy, publish a release,
install a phone binary, provision a gateway or spend inference. No new packages,
software installations, Tailscale changes, real notifications or installed service
changes occurred. Preserve older drafts/worktrees/private browser profiles.

Next engineering boundary remains a supported least-privilege conversation
connector. Current backend supplies no live conversation discovery/read/capture,
replies, images, question/approval responses, Claude/Codex adapter, automatic tool
detection, cross-device collector, background review notification, usage-reset
detection or execution scheduler. Herdr remains one integration, not source of
truth. Never fill these gaps with fake conversations, private-profile scraping,
raw runtime proxying or duplicate inference runs. No host `hc schema` invocation.
