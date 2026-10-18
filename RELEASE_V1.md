# Nodus 1.0 release preparation

Status: controller/browser version 1.0.3 is installed and independently verified on DebianServer; both services are active and enabled. The iPhone 1.0.2 build 5 is signed and installed and can load the updated web UI without reinstalling. Existing ntfy delivery is confirmed on the phone; final compact-layout and Normal-alert delivery checks remain pending. The 1.0.3 release build passes 47 frontend tests, 54 backend tests, five installer tests, three Swift policy tests, TypeScript, scoped lint and both builds. Existing aiohttp warnings and three tracked build-tool dependency advisories remain.

## Security changes

- Terminal gateway body reception now has a ten-second absolute budget. Incomplete Content-Length and chunked requests receive 408 and a closed connection before reaching the API.
- Pairing responses must contain bounded, correctly formatted identifiers and credentials. Only the intended fields are saved; the response cannot replace the controller address chosen by the user.
- Browser response policy disallows child frames and off-origin form submission, and disables unused camera, microphone, location, payment, and USB features.

Existing pairing attempts/expiry, token hashing, confirmation ownership, operation deduplication, revocation, SSH host checking, non-root terminal service, private routing, and device configuration behavior are preserved.

The review used [Sentry Security Review](https://github.com/getsentry/skills/tree/main/skills/security-review) and the Trail of Bits [Audit Context Building](https://github.com/trailofbits/skills/tree/main/plugins/audit-context-building), [Sharp Edges](https://github.com/trailofbits/skills/tree/main/plugins/sharp-edges), and [Post-Patch Validation](https://github.com/trailofbits/skills/tree/main/plugins/post-patch-validation) guidance. Ponytail was used to keep remediation small. This is scoped source hardening with local evidence, not a security certification or complete independent audit.

## Verification

- 43 backend tests and 42 frontend tests pass in an OS-enforced sandbox, including five dependency/install compatibility checks.
- Baseline-versus-patched checks reproduce the incomplete-body issue using two HTTP framings. Both fail the safety assertion on baseline and pass after the patch. Complete authenticated requests retain their body, query, and Authorization header.
- Trail of Bits validation result for the first-party security patch: complete, no failures or evidence gaps in the supplied seven checks, human review still required. Dependency checks have separate evidence and do not change that pinned result.
- Offline web export, TypeScript, scoped client/install-script/test lint, and whitespace checks pass with the approved dependency updates. Test fixtures use dummy credentials and local echo processes, never real SSH or power commands. The export produced no warnings; backend tests retain aiohttp AppKey/bare-handler warnings.
- A high-specificity source scan found no embedded private-key blocks, AWS access-key IDs, or GitHub token patterns in the reviewed first-party runtime files. This does not establish that no secret of any kind exists.

Evidence directory: `/home/your-user/Storage/Documents/PowerControl/release-v1-security-2026-10-18/`.

## Dependency gate

After explicit approval, exact overrides updated three transitive packages. The lockfile changed only those three package entries plus the root install-script flag. Installation disabled dependency lifecycle scripts. The repeated npm registry check now matches three package names, down from six.

| Package | Installed | Current assessment |
| --- | --- | --- |
| decode-uri-component | 0.5.0 | Updated. The existing query-string 7.1.3 consumer uses a guarded one-line default-export compatibility patch. Expo navigation parsing/serialization, Unicode, spaces, device IDs, malformed input, and the offline export pass. |
| shell-quote | 1.12.0 | Updated. Normal argument round trips pass; line terminators after comment tokens are rejected. |
| source-map-js | 1.2.2 | Updated. Normal source mappings pass; excessive indexed section offsets are rejected. |
| braces | 3.0.3 | Build/file-matching tooling. Registry advisory lists no patched version at review time. Avoid building untrusted projects/patterns. |
| node-forge | 1.4.0 | Expo signing/development tooling. Registry advisory lists no patched version at review time. No application token verification uses this package. |
| uuid | 7.0.3 | Xcode project tooling expects the old major. Advisory concerns supplied-buffer behavior in v3/v5/v6; no first-party app use was found. Requires upstream-compatible migration or documented reachability decision. |

The approved runtime decoder gate is resolved locally. In isolated subprocesses, 8,192 malformed percent bytes exceed the old decoder's one-second deadline and complete with the new decoder. Separate safety assertions fail on old shell-quote/source-map-js and pass on their updated versions. These establish library behavior, not deployed exploitation. A smaller 32-byte decoder control passes on both versions; that evidence is retained too.

`scripts/patch-query-string.cjs` runs on normal npm installation. It checks both package versions and the exact original query-string source hash, changes only the decoder import, and is safe to repeat. It fails closed if upstream source changes. When installing with `npm ci --ignore-scripts`, explicitly run `node scripts/patch-query-string.cjs` afterward, before tests or export. Node 24.21.0 was tested; the project requires Expo 57's supported Node version. Remove this compatibility patch when Expo's query-string consumer supports the patched decoder directly.

The three remaining advisory matches are not a clean dependency audit. No first-party runtime import of these packages was found, but the development/signing toolchain is still affected. Do not process untrusted projects, matching patterns, signing material, or source maps in that toolchain. Two have no published patched release in the registry metadata checked on 18 October; uuid needs a compatible upstream major migration. Track these before broader distribution, and reassess the actual signing workflow before using it.

## iPhone route using xtool

[xtool](https://github.com/xtool-org/xtool) builds SwiftPM iOS applications and can sign/install them from Linux. It does not currently directly build this Expo/React Native project; upstream [request #364](https://github.com/xtool-org/xtool/issues/364) is open.

The xtool option is a SwiftUI/WKWebView app under `iphone/`, hosting the existing private HTTPS UI. It preserves the reviewed interface and web terminal without a React Native toolchain migration. The resulting app has web-rendered content, not native React Native terminal rendering. The unsigned IPA builds successfully on the GitHub Mac runner for arm64 and iOS 17 or later. Signing and installation succeeded on the connected iPhone; final physical-phone verification remains pending.

The shell asks for a private controller address, keeps default certificate checks, permits only the explicitly selected HTTPS origin, uses persistent origin-isolated web storage, and has no JavaScript-to-native command bridge or HTTP/TLS bypass. It supports saved controller addresses and uses the existing web pairing flow inside each origin. Safari pairing data does not automatically migrate; pair again in that app. It still requires Tailscale connectivity and a running controller. Two origin-policy tests pass, and the app compiles with warnings treated as errors using checksum-pinned xtool. WebKit navigation and authentication delegates use the current async signatures. Terminal keyboard/backgrounding and safe-area behavior need physical-phone testing.

The existing native React Native terminal component is a placeholder; shipping that build as though all web features were native would be misleading. A full React Native iOS release instead needs a supported macOS/EAS build workflow and native terminal work.

The verified xtool release is 1.22.2, published 14 October 2026. The installed `/usr/local/bin/xtool` matches the release's published x86_64 asset SHA-256. usbmuxd and libimobiledevice utilities are present; Swift is not on PATH. Source inspection confirms `xtool install` signs/installs an existing IPA after `xtool auth`, without invoking SDK setup. Therefore a GitHub Mac runner can build the unsigned IPA, then this Linux computer can sign/install it without a local SDK. Apple authentication was completed locally by the operator; xtool signed and installed the app. Credentials are not stored in this repository.

According to the [version-pinned Linux guide](https://github.com/xtool-org/xtool/blob/1.22.2/Documentation/xtool.docc/Installation-Linux.md), setup requires Swift 6.4, an Xcode 27 XIP obtained directly from Apple, Apple authentication through `xtool setup`, and USB connection/trust. For free accounts, the documented password flow uses private Apple APIs. Enter credentials locally, never in chat. Accepting Apple's agreements is a user action.

Apple's [Personal Team rules](https://developer.apple.com/help/account/basics/about-your-developer-account/) still apply: free provisioning expires after seven days and needs renewal/reinstallation. xtool can make that a Linux-computer workflow; it does not remove signing expiry or guarantee compatibility with future Apple API changes.

## Remaining release steps

1. The verified controller archive and unsigned iPhone IPA are published in the private [v1.0.0 prerelease](https://github.com/Lanciouss/nodus/releases/tag/v1.0.0). Both clean-checkout CI jobs pass; the missing generated Expo type reference and WebKit delegate compiler warnings were resolved before release.
2. Review the three remaining build/signing-tool advisories. The approved dependency updates are implemented and verified; dependency risk is not entirely eliminated.
3. Run supervised pairing, wake, cancellation, schedule, and terminal tests. The installer preserves the existing bridge, SSH setup, and private routes; actual power operations were not exercised by the deployment check. The controller uses aiohttp 3.14.5.
4. Connect the iPhone, sign in to Apple locally with xtool, perform trust/Developer Mode steps, sign/install the downloaded IPA, pair, and verify actual phone behavior. The app has been signed and installed locally. Final phone behavior still needs verification; this is not an App Store release.

## Installed controller artifact

`nodus-controller-1.0.0-linux.tar.gz` SHA-256: `ecd92f902c28cc06b8f01098213f7f69eb2cdac044e3a16e0bd990c4463ca76f`.

The bounded offline build, TypeScript, lint, 42 frontend tests, 43 backend tests, and four installer tests passed. The installer was tested for tampering, symlink/traversal rejection, unsafe permissions, and failed-activation rollback. The operator installed the staged release successfully; rollback backup: `/var/backups/nodus-EXAMPLE`. Existing power-control state was not overwritten. Evidence: `/home/your-user/Storage/Documents/PowerControl/release-v1-2026-10-18/`.

This first controller download is a v4 **upgrade**, with explicit preflight requirements. It is not yet a standalone installer for arbitrary new servers. That limit is stated in the short GitHub guide and packaged setup instructions.

## 1.0.1 notification boundary

The selected controller’s main frame can request local notification permission, submit a bounded title/body notification, or open the saved-address sheet from Settings. The native bridge rejects other origins and subframes; it has no arbitrary URL opener, filesystem access, shell execution, or token access. Swift tests reject extra fields and control characters. The existing HTTPS navigation restriction and certificate verification remain in place.

Notification API routes require existing pairing authentication. Delivery preferences are pairing-scoped. Test messages accept no content or credentials and are limited to one per minute. The background relay uses the existing administrator-owned ntfy publisher with fixed executable/argument structure, a ten-second subprocess deadline, no shell, and no caller-supplied destination. Command results, state changes, shutdown warnings, reminders, and terminal-disconnect records use bounded generic messages; no terminal output, pairing tokens, or private keys are published. Persisted delivery IDs prevent ordinary restart replay; a crash between ntfy acceptance and saving its receipt can still duplicate delivery. Existing Telegram/ntfy scheduler behavior is preserved. Normal delivery cannot receive fresh server events while iOS suspends the app; ntfy background delivery requires its subscribed iPhone app and functioning upstream push configuration.
