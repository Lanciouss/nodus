# Navigation motion pass — 2026-11-02

Owner requested consistent navigation transitions while preserving the logo, themes, existing morphs and device/terminal semantics. No dependencies, backend, API calls, authentication or live configuration changed.

## Findings and changes

1. Retained routes and browser history could reuse a scene without replaying its CSS mount animation. A shared content-entry hook handles entered/refocused scenes and query changes without remounting them. Route actions remain immediate; only the rendered destination animates. An experimental queued snapshot fallback lost a rapid second click in preview and was discarded. The same tab → Devices → Controls sequence passed after restoring immediate routing.
2. Content entry yields to existing snapshots/morphs, cancels on interruption, reduced motion or hiding, and removes the duplicate CSS mount animation. Unknown browser-history direction uses a fade rather than inventing spatial travel. Browser history only changes visual direction; it never queues navigation.
3. Terminal panes previously changed with display toggles alone. Their activation and picker now receive brief entry motion. Panes stay mounted; sockets and leave/close confirmations retain their original lifecycle.
4. Dialog open/close already had paired motion. Internal title/step changes now receive a small entry without stacking another animation on opening.
5. Local state snapshot transitions track their lifetime to suppress duplicate entries. A transition API setup failure commits the state change once, including failure after the callback runs.

## Route and surface coverage

| Surface | Mechanism |
| --- | --- |
| Devices, Terminal, Schedule, Settings; desktop sidebar/mobile dock | Immediate existing router, shared destination entry |
| Welcome, Connect, Account, Profiles, not-found | Shared scene entry; existing account morph retained |
| Device detail and return to Devices | Existing Controls morph; retained map route/selection |
| Device add/edit/pair and schedule editor | Existing EditorSheet entrance/exit |
| Settings dialogs and notification setup steps | Existing open/close; local entry when title/step changes |
| Terminal picker and tab activation | Entry without remounting live panes |
| Map/List and device-card selection/swiping | Existing scene/gesture motion retained |
| Browser Back/Forward/direct link | Focused scene entry; history does not enqueue routing |

Page entry uses the existing 240 ms timing; local entry uses 160 ms. New animations use transform and opacity only. Native Expo stacks retain existing behavior; the actual iPhone shell renders the web implementation in WKWebView. Reduced Motion, background views and missing animation capabilities intentionally remain quiet.

## Verification

All 71 frontend tests, scoped ESLint and TypeScript pass. Offline web export emits 16 routes. Tests cover retained activation, reduced-motion cancellation, modal steps, terminal lifecycle/leave guards, browser history, stale callbacks, transition setup failure and Controls return routing. The original 85 backend and 7 installer baseline tests passed before this UI-only patch and were not needlessly rerun.

Browser checks used a production export with synthetic loopback fixtures and no real power/SSH adapter. Verified: main navigation, Map/List switching, pointer and keyboard Controls entry, browser Back, schedule editor open/Escape/return focus, Appearance open/Escape/return focus, notification setup/back/done, terminal picker/two-tab switching by pointer and arrow key, and navigation with Reduce Motion enabled. The final rapid tab → Devices → Controls reproduction passed. Obsidian and Midnight rendered correctly. Document scrollWidth equalled viewport width at 375, 768, 1024 and 1440 pixels in the sampled routes; this is scoped evidence, not a claim that every possible form/error state was exhaustively tested. Console error/warning query returned no entries.

Artifacts are stored outside the repository at `/home/your-user/Storage/Documents/PowerControl/v1a-2026-11-01/`: navigation screenshots, check records and build output. Screenshot timing cannot establish FPS or animation smoothness; native frame traces were unavailable through the browser tool. Real SSH session testing and physical-phone verification of this new web patch remain NOT RUN; the owner deferred phone testing until the remaining work is ready. The separate native build 11 notch/header fix is already owner-verified.

After explicit owner approval, the existing backup/rollback installer deployed candidate 1.1.3-motion.1. Its backend payload is byte-for-byte identical to the previously installed files. Both services recovered with HTTP 200/API v1; the live release marker and JavaScript SHA-256 match the tested candidate. Backup: `/var/backups/nodus-fkm125y6`. The separate iPhone shell remains 1.1.2 build 11, confirmed through installed-app metadata. Source review: https://github.com/Lanciouss/nodus/pull/2 (not merged). No real power action or provider profile was used. No data migration is required; the existing installer backup provides the deployment rollback path.
