# Existing UI baseline — owner correction, 2026-11-09

## Current instruction

The owner rejected the shown AI connection-controls presentation as unlike the existing app and explicitly directed the agent to inspect the repository itself. Preserve and extend the built Nodus interface. Do not ask the owner for screenshots already supplied by the repository; do not continue either rejected Astryx mockup or the stacked AI workspace as an approved design. No new frontend edits or deployment were performed during this corrective inspection.

## Verified repository sources

Remote refs were read through authenticated GitHub and these branches fetched without switching or overwriting the dirty worktree:

| Role | Branch / commit | Evidence |
| --- | --- | --- |
| Existing mobile appearance | `docs/images/mobile-devices.png`, `mobile-controls.png`, `mobile-appearance.png` | Embedded in README lines 11–20; described there as actual mobile browser captures with sample devices. Added by `8ae547b`. They are existing references, not new mockups or current live-state evidence. |
| Deployed web motion baseline | `work/navigation-motion-2026-11-02` / `896858f67a11900578bf437c1b8f1a61a4d32b01` | `docs/plans/navigation-motion.md` records approved installation of `1.1.3-motion.1`, preservation of backend bytes and separate native build 11. Parent freshly read the live release marker and both HTTP 200/API v1 health endpoints. |
| Existing iPhone shell baseline | `work/iphone-fullscreen-2026-11-01` / `514b8d5ffb0ce83f6da02355c83efdd3c13e92fc` | `iphone/Info.plist` is 1.1.2 build 11. The motion handoff records owner-verified physical-phone status and installed metadata; this inspection did not independently access the phone. |
| Separate, non-baseline phone experiment | `work/iphone-workspace-2026-11-02` / `3d28c1fee2b7a50667c6ace6c757b1a48a8f6457` | 1.2.0 build 12 adds a port-8445 ChatGPT viewer frame exception. The product roadmap dropped that work. Do not select it merely because its version is higher. |
| Current AI draft | `work/agent-hub-contract-2026-11-08` / `42ef0c51f80f4d1786d4c056ff0e4df95a65224a`, plus local `work/ai-connections-2026-11-09` changes | Contains the previously rejected stacked AI presentation. Backend source/test progress is not UI acceptance. |

## Existing implementation to preserve

- `src/components/workspace/device-workspace.tsx`: Map/List switch, device topology and status, remembered selection, swipeable device-card carousel, established Controls and Terminal routing.
- `src/components/workspace/device-overview-card.tsx`: device identity/status, uptime, selected-card wave and compact existing actions. AI statistics are an additive draft change, not permission to replace this surface.
- `src/components/power/screen-shell.tsx`: existing header, ambient background, mobile dock, desktop sidebar and safe-area behavior.
- `src/components/power/bottom-nav.tsx`: compact existing dock. The deployed baseline has Devices, Terminal, Schedule and Settings; a previously requested additive AI destination is not approval of the rejected AI page composition.
- `src/theme/typography.ts`, `themes.ts`, `tokens.ts`, `reference-palette.ts`: Geist / GeistSemiBold / GeistMono, existing logo display fonts and five themes (Obsidian, Midnight, Graphite, Ember, Aurora).
- Existing Controls morph, retained map position, account/dialog behavior, terminal pane lifetime, reduced motion and route-entry motion must remain intact.

Comparison with the motion branch found the device-workspace and theme files unchanged in the current draft; the shell, dock and overview-card have later additive AI/account changes. Reusing their palette alone does not validate the new AI composition.

## Build correction

Run https://github.com/Lanciouss/nodus/actions/runs/42619115276 succeeded for controller and iPhone, with publish skipped. It was dispatched from `42ef0c51f80f4d1786d4c056ff0e4df95a65224a`, whose iPhone metadata is still **1.1.2 build 10**. The downloaded IPA checksum matches its sidecar and has no embedded provisioning profile. It is **not** an updated build-11-based phone deliverable and must not be offered as an upgrade. It was not installed. No more builds or deployment were triggered by the baseline inspection.

## Local draft status, not acceptance

The server consent/capability work remains local and unaccepted as a production release. Two initial review defects were fixed and parent reruns passed **95 frontend, 196 backend and 7 installer fixture tests**, TypeScript and scoped lint. Independent re-review remains open. The controller packaging allowlist still omits the new connection modules; installer fixtures alone do not establish release-payload completeness. No real conversations, replies, attachments, capture or runtime provisioning are implemented/enabled.

The rejected connection screenshots remain evidence only under `evidence/ai-connections/`; do not reuse them as approved design references. The selected deployed app was not modified. Direct browser access was unpaired, but that is not a reason to ignore the repository's populated reference images.

## Inspection limits and next boundary

Parent read the actual source and repository image references. Its `vision_analyze` service returned HTTP 401; source/DOM inspection is not pixel review. The independent image comparison also returned HTTP 401 and could not access the attachments as visible pixels. That reviewer corroborated the shell, map, carousel and dock behavior from four source components only; it did not verify screenshot differences, Controls/Appearance composition or pixel fidelity. Visual comparison remains BLOCKED, not passed. Repository captures were delivered to the owner directly and remain the preservation references.

Any next implementation must extend the existing components and documented motion baseline, with the build-11 native shell preserved. Keep backend acceptance, visible UI acceptance, native signing/install and production deployment separate. No merge to main or deployment is authorized by this document.
