# Power Control redesign proposal

> The owner rejected this standalone dashboard concept. See the current [visual polish proposal](POWER_CONTROL_POLISH_2026-11-21.md) for the approved scope.

**November 21, 2026 · Design review**

Power Control opens on your devices. You should be able to tell which ones are reachable, find the controls for a particular machine, and see what happened to your last command. The redesign makes those tasks the center of the app. The preview uses fictional devices and runs entirely in the browser.

## Navigation

| Destination | Phone | Web |
| --- | --- | --- |
| **Devices** | Lists grouped by room or purpose. Tap a device for its status and controls. A compact back link returns to the same group, map/list choice, and scroll position in the implementation. | A labeled side rail and a split workspace. Select a device on the left to show its details on the right. |
| **Automations** | Next runs and paused schedules. Open a schedule to edit it. | Same flow with space to show device, recurrence, next run, and timezone side by side. |
| **Activity** | A chronological list with a device filter. Show the action, time, device, and outcome. | Same data, with controls for device and outcome filters as the history grows. |
| **Settings** | Account and access, notifications, appearance, and advanced tools. One title per subpage with Back in the header. | Grouped settings rows. Keep the selected destination in the rail. |

- **List first, Map one tap away.** The map preserves the topology for people who use it. Both views open the same device detail and share the selection. Keep the existing app mark once in the shell and use each OS mark in its brand color.
- **Power actions** sits directly below the device name and status. The dashboard has one primary action, **Add device**. Device details have one primary action, **Power actions**.
- **Terminal** stays available in device options and Settings → Advanced. Preserve its multi-tab behavior and existing exit confirmation when changing navigation. The AI tab and orchestration are out of this product direction. Retain their experimental branches separately.
- The phone dock stays labeled and within the bottom safe area. Use a quiet page transition and press feedback, with reduced-motion support. Save morphing for a useful change of context, such as an expanded device card. Keep dialog and command transitions predictable.

## Buttons and interactions

| Control | Treatment | Feedback and safety |
| --- | --- | --- |
| Add device, Pair controller, Save schedule | Filled label with a leading icon only where it improves recognition. One primary action per surface. | Lock repeat submission while pending. Keep entered details on recoverable failure. |
| Power actions | Labeled trigger on the selected device. Anchored menu on desktop and bottom sheet on phone, using the same action order. | Show why an action is unavailable, for example **Requires a wake relay**. Capability and reachability checks come from the controller. |
| Wake, Keep on today, Skip next run, Cancel shutdown | Named rows or secondary actions. Surface cancel alongside that specific pending shutdown, when the backend allows it. | Show the device and affected occurrence. Refresh stale status before sending. Wake sent means the packet was sent. Online requires a fresh heartbeat. |
| Shut down, Restart, Sleep, Hibernate | Named operations. Show only supported actions or give a useful availability reason. Use red for the consequential confirmation action. | Show the machine, expected outcome, and immediate or scheduled timing. Default focus to Cancel. Restart, sleep, and hibernate need new tested capability support before launch. |
| Remove device, Revoke access, Sign out | Separate from routine edits. Give each operation its own precise label and clear scope. | Explain removal versus revocation. Check managed dependencies and confirm loss of access. Use the existing server-side revocation path. |
| Back, Close, Refresh, Device options | Quiet icon buttons with accessible names, a visible focus ring, and pointer tooltips. Use a text Back label where the destination matters. | Restore focus after dismissal. Refresh in place. Avoid duplicate Back and Done controls. |
| List/Map, groups, activity filters | Segmented choice for two modes. Select or filter control for longer lists. Linked rows for navigation. | Expose selected state by fill and semantics. Use text and a dot for device state. Keep timestamps as plain metadata. |
| Notification delivery, appearance, motion, schedule enabled | Labeled on/off switches for immediate settings. A select or radio group for several modes. Use a field within the schedule form when saving is required. | Indicate state by thumb position and assistive text. Red means danger or failure. Off is neutral. |
| Retry, notifications, connection recovery | Quiet refresh or a labeled recovery action beside the affected item. | Distinguish **Sending**, **Accepted**, **Confirmed**, **Failed**, and **Outcome unconfirmed**. If the reply is lost, look up the original request or refresh before offering another command. |

### Astryx reference

Reviewed the upstream repo and local checkout `d7326d9e77dd78adeafaf6e790bc67b6d11371f1`. The proposed shell adapts Astryx SideNav and selection patterns to a labeled phone dock, uses its Button and IconButton emphasis rules, and follows its adaptive menu and AlertDialog patterns. It also borrows the distinction between Switch, selection controls, and status badges. The prototype uses Power Control’s existing mark and Geist typography, a subdued teal accent, low-contrast surface borders, and semantic status colors. Desktop and phone share the same visual vocabulary.

- [Astryx source and React DOM requirements](https://github.com/meta/astryx)
- [Button and loading states](https://github.com/meta/astryx/blob/d7326d9e77dd78adeafaf6e790bc67b6d11371f1/packages/core/src/Button/Button.doc.mjs)
- [Adaptive action menu](https://github.com/meta/astryx/blob/d7326d9e77dd78adeafaf6e790bc67b6d11371f1/packages/core/src/DropdownMenu/DropdownMenu.doc.mjs)
- [Consequential action dialog](https://github.com/meta/astryx/blob/d7326d9e77dd78adeafaf6e790bc67b6d11371f1/packages/core/src/AlertDialog/AlertDialog.doc.mjs)

## Source audit

Reviewed source from `133f7ad5b1176b07f79fef127382b2a3f8d9436f` and historical mobile captures. Installed state and hardware were outside this review.

| Area | Existing implementation worth keeping | Product gap |
| --- | --- | --- |
| Client | Expo and React Native Web with Expo Router, theming, phone dock, desktop rail, map/list, selected-device card, and a Swift iPhone web shell with existing safe-area and alert handling. | Device details, schedules, and settings mix radial buttons, header icons, and sheets. Give them a shared hierarchy and simpler subpages. |
| Connectivity | Private HTTPS via Tailscale Serve. Pairing codes and an owner account. Same-origin web app with native secure credential storage where used. | Guided controller enrollment and clearer recovery for bad addresses, expired codes, controller outages, and revoked access. |
| Controller | Python API with capability checks, expiring prepare/execute confirmation, request deduplication and status lookup. Existing local and laptop power paths provide wake, shutdown, cancel, keep-on, and schedule editing where supported. | The legacy adapter has fixed controller/laptop target IDs, not a generalized fleet registry. Build enrollment and capability discovery before claiming arbitrary-device support. |
| State and monitoring | Reachability, OS, controller uptime, next schedule, and bounded event/notification information where reported. | Unreachable is ambiguous. True sleeping/offline state needs explicit evidence. Activity needs a user-facing, permission-scoped history with retention and outcome reconciliation. CPU/memory can wait. |
| Schedules and alerts | Recurring boot and shutdown, next occurrence, skip where supported, and Normal or ntfy alerts. | Add timezone, missed-run and daylight-saving handling tests before extending to one-time commands or rules. Existing iPhone Normal delivery depends on a running app. |
| Packaging and tests | Release installer, service units, controller and SSH setup documents, and API, auth, schedule, installer and frontend tests. | Fresh-install testing away from the original lab, two unrelated managed devices, physical wake validation, Android acceptance, and signed distribution remain work. Existing screenshots and tests do not establish those results. |

## Architecture and stack

Keep Expo Router and the existing cross-platform UI. Implement Astryx interaction patterns with shared React Native primitives and design tokens. Astryx ships web React and CSS components, so substituting it directly would create a separate native implementation. The preview demonstrates the pattern without adding runtime dependencies.

Keep the Python controller for the MVP and preserve its API while improving enrollment and action history. Use SQLite when the registry and command history become transactional multi-device data. It fits a single-controller service and keeps backup and restore simple. Before switching existing state, test a reversible migration and concurrent claims. Keep the existing systemd path first. Compose is an optional packaging phase and may still need a small host-side helper for hardware operations.

```mermaid
flowchart LR
    Client[Phone or web app] -->|Private HTTPS| Hub[Power Control controller]
    Hub --> Store[(Device registry, schedules, action history)]
    Hub -->|Allowlisted operation| Agent[Managed device agent]
    Agent -->|Capabilities, status, result| Hub
    Agent -->|Restricted request| OS[Operating system power interface]
    Hub -->|Configured local sender| Relay[Wake-on-LAN relay]
    Relay -->|LAN magic packet| NIC[Wake-capable network adapter]
    Hub -->|Optional| Alerts[Notification delivery]
```

### Security decisions

- Enroll each device with a short-lived, single-use grant. Bind credentials to one device and one controller, with rotation, revocation and auditable access changes.
- Validate supported actions and parameters on the controller and device. Run the agent without broad administrator access and isolate privileged power calls in an OS-specific helper. Keep Terminal as a separate SSH feature with separate authorization. No power action requires general shell access.
- Bind confirmation to device, action, parameters, actor, revision where needed, and expiry. Record the request before dispatch. Reuse the same request ID when resolving uncertainty and deduplicate on both ends once the new agent exists.
- Differentiate acknowledgement from device-confirmed outcome. A sleeping or shut-down device may disconnect before it can confirm. After a timeout, show **Outcome unconfirmed** and reconcile through recorded command state and fresh observations.
- Keep management endpoints private, prevent replay and cross-device access, and review browser session handling, pairing brute force, command injection, and compromised-agent containment before broad distribution. Keep credentials and private topology out of bundles and public Git artifacts.

### Hardware and network limits

| Capability | Dependency |
| --- | --- |
| Wake-on-LAN | Compatible hardware and firmware, standby power, and a configured local sender or reachable relay. A VPN reaches a live relay. It cannot receive a packet for a powered-off host. Test sleep and full shutdown separately. |
| Scheduled boot | Supported RTC or firmware alarm, or a working independent wake relay. A shut-down sole controller cannot run the schedule itself. |
| Shut down, restart, sleep, hibernate | The device must be reachable to accept the request and the OS helper must have narrowly scoped permission. Sleep states vary by hardware and OS. |
| Status | A missing heartbeat can mean sleep, power loss, network failure, or agent failure. Use **Unavailable** or **Unknown** when there is no independent evidence. |

## MVP and rollout

1. **Approve the navigation and action hierarchy.** Review the fixture at 360 and 430 px, using the Devices → Power actions → Cancel or Confirm → Activity path. Validate a single header per screen and safe-area spacing.
2. **Ship the UI on existing capabilities in an isolated branch.** Preserve pairing, saved profiles, schedule edit/skip behavior, notifications, map selection, and terminal exit protection. Show capability-gated controls. Acceptance requires keyboard/touch navigation, focus return, offline and unpaired states, reduced motion, and no regression in existing tests.
3. **Make the first Linux package reusable.** Enroll two unrelated Linux machines using the same guide and no hardcoded IDs. Verify capability reporting, one command per request under retry and reconnect, failed/uncertain states, revoked-device denial, and installer rollback.
4. **Make automation and history trustworthy.** Verify recurring wake and shutdown, cancellation when supported, timezone and stale-revision handling, and matching user-visible activity. Perform any disruptive hardware test on a designated device with an operator present.
5. **Expand selectively.** Add supported Windows and macOS power operations and validate Android and iPhone builds. Add one-time schedules after recurring reliability is proven. Defer arbitrary routines, CPU/memory dashboards, remote desktop, hosted accounts, and AI integration.

The prototype is a design artifact. It uses local sample data for groups, power states, schedules, and activity. It does not pair devices, read installed state, persist preferences, or send commands. The preview shows the proposed navigation and interaction, while the rollout describes the backend features needed to deliver it.

## Handoff

Run the [design prototype](../prototypes/power-control/index.html) from this checkout using a static server rooted at the repository. The prototype reads only its local static assets. It never contacts a controller. It uses existing Geist font assets and the existing Power Control mark. The three OS marks are adapted from the existing Simple Icons paths documented in [third-party notices](../../THIRD_PARTY_NOTICES.md).

Verified in a fresh Chromium profile using fictional data at 360, 390, 430, 768, 1024, and 1336 px. Thirty route and viewport checks found no horizontal overflow. Exercised list/map, device navigation focus, the mobile power sheet, disabled Restart, Escape and focus return, simulated shutdown and device-filtered Activity, schedule save, light theme, and reduced motion. Captured desktop and phone views in the local design workspace. Native safe areas, actual hardware capabilities, and production enrollment were outside this design review.

Base reviewed `133f7ad5b1176b07f79fef127382b2a3f8d9436f`. The historical AI and orchestration handoffs are retained as reference. The owner redirected the product to remote power management on November 21. Continue from this proposal only after visible design approval. Select the verified deployed power-control baseline before any app work. Do not use the AI draft as an accepted client baseline or change runtime code, releases, installed services, private connectivity, or phone builds as part of this design checkpoint.
