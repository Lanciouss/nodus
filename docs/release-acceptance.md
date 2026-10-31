# Before a wider release

[Install and pair](quickstart.md) · [Dependency decisions](dependency-decisions.md)

Nodus 1.1.2 is a private beta for existing v4 controllers. The archive deliberately refuses a fresh or unrecognized controller. It does not install the older scheduler, shutdown manager, or laptop power bridge. A standalone installer remains separate work before onboarding arbitrary new servers.

## Checked automatically

The test suites cover owner setup, password hashing, per-client expiry/revocation, shared-workspace conflicts and atomic validation, sign-out navigation, appearance synchronization, morph reversal/reduced motion, fixed OS colors, pairing validation and isolation, bounded requests, operation recovery, schedules, notification destinations, terminal authentication and expiry, hidden-tab input, terminal exit decisions, compact topology, payload tampering, upgrade and rollback. CI exports the production web UI, checks TypeScript and the changed files with ESLint, then builds/tests the unsigned iPhone shell. These checks do not prove physical hardware behavior.

## Owner acceptance

Use a test device or a time when stopping the target is safe. Never run a shutdown on the controller while depending on its terminal connection.

| Check | Expected result | Status on 23 October 2026 |
| --- | --- | --- |
| Pairing and laptop identity | Fresh code connects only the intended controller; laptop shell runs as its normal user | Owner previously confirmed laptop terminal works |
| Laptop logo | Device reports Arch and shows the Arch mark | Owner confirmed |
| Four terminal tabs | Switching retains each shell; hidden tabs receive no keyboard input | Automated lifecycle/gateway checks; phone repeat pending |
| Leave Terminal | Stay retains shells; Disconnect and leave closes all; individual close affects one | Automated exit checks; updated-phone repeat pending |
| Connection loss | Clear disconnected state; reconnect never replays commands | Gateway/client checks; physical Tailscale interruption pending |
| Phone layout and motion | No clipped controls or safe-area gaps; fast interruptions; reduced motion pauses decorations | Browser checks; physical acceptance pending |
| Keyboard/accessibility | Paste, Ctrl keys, larger text and VoiceOver work; close control and footer remain reachable | Physical check pending |
| Sustained animation | Ten minutes of swiping/navigation without heat or stutter; repeat in Low Power Mode | Physical profiling pending; no FPS or battery claim |
| Alerts | Normal test while foregrounded; own ntfy topic receives background alert | Existing ntfy owner-confirmed; Normal device repeat pending |
| Power and schedules | Supervised wake, cancel, skip, end date, custom days, RTC alarm and reboot persistence work | Hardware check pending |
| Install/rollback | Correct version becomes healthy; rollback preserves pairings, schedules and targets | Isolated installer tests; new live upgrade pending |

## iPhone signing and renewal

The IPA is unsigned. Sign/install on your computer with `xtool install --usb ./Nodus-1.1.2-unsigned.ipa`. Use `xtool auth` locally if needed; never put Apple passwords or verification codes in chat or this repository. Keep the same Apple team and bundle identifier when renewing. Do not delete the existing app just to renew it; deleting removes its local profiles and pairing storage.

Free Personal Team provisioning expires after seven days. Renew by signing/installing again before expiry. The IPA is not a direct Safari install and is not an App Store release. The private HTTPS web app is the alternative without a native signing renewal. Broader native distribution needs an appropriate Apple distribution workflow; the current free-signing route is intended for the owner’s phone. [Apple account limits](https://developer.apple.com/help/account/basics/about-your-developer-account/) · [xtool](https://github.com/xtool-org/xtool).

Normal alerts depend on the app receiving events while running. This free-signed build has no remote Apple push channel. Use the separate subscribed ntfy app for background delivery.
