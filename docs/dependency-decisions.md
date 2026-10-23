# Build dependency decisions

Reviewed 23 October 2026 against the lockfile and a fresh `npm audit --json`. The audit still reports three underlying advisories across 23 dependency entries. This is a tracked risk decision for the private beta, not a clean audit or a security certification.

| Dependency | Finding and usage | Decision |
| --- | --- | --- |
| braces 3.0.3 | [Nested-pattern stack exhaustion](https://github.com/advisories/GHSA-vfj7-8cjw-p6xm). Used by build globbing; this release builds a trusted fixed source tree, not user-submitted glob patterns. npm currently lists no patched release. | Keep locked; export offline with bounded processes/resources in local verification. Never build an untrusted checkout with release credentials. Reassess when upstream publishes a fix. |
| node-forge 1.4.0 | [RSA signature verification parsing](https://github.com/advisories/GHSA-86w9-cpqp-85rv). Expo certificate tooling calls certificate/signature verification. The shipped controller is Python plus a static web export; it does not run the Expo development or certificate-signing service. The iPhone workflow uses xtool, not this Expo signing path. No patched npm release is currently listed. | Keep locked; do not enable an Expo development/signing endpoint as production infrastructure. Reassess before using Expo signing or accepting external certificate material. |
| uuid 7.0.3 through xcode 3.0.1 | [Supplied-buffer bounds in v3/v5/v6](https://github.com/advisories/GHSA-w5hq-g745-h8pq). The inspected xcode caller uses `uuid.v4()` without a supplied buffer. | Affected functions were not found on that caller’s path. Retain the upstream-compatible lock; use an upstream-compatible upgrade when available rather than forcing an untested major override. |

The absence of a known runtime path does not prove a dependency harmless. Re-run the audit before each broader release, compare upstream fixes, and update the decision if the toolchain or inputs change. Do not use `npm audit fix --force`: its current proposal includes an incompatible downgrade from Expo 57 to Expo 44.

Previously approved patches for decode-uri-component, shell-quote and source-map-js remain pinned and covered by compatibility/regression tests. CI installs locked dependencies with scripts disabled, then runs only the repository’s reviewed decoder compatibility patch. The controller download includes no `node_modules` or npm build server.
