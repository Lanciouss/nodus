# Recovery checkpoints — not release payloads

## Backend snapshot

`agent-hub-backend.patch` preserves the ten changed/new backend source, test and
service-template files captured from the separate local backend worktree.
`agent-hub-backend.json` records the capture time, base commit, file hashes and
patch hash. **The snapshot is unreviewed work in progress.** Concurrent fix work
may have progressed after capture. Review findings are not closed by this backup.

The runtime `backend/` on this context branch remains the original baseline.
The archived patch is not automatically imported, applied, packaged or deployed.
The original pre-review 135-test pass is historical, not certification of every
subsequent captured edit. The older `../AGENT_HUB_SOURCE_SHA256SUMS` belongs to
that pre-review implementation; use this checkpoint's JSON manifest for this patch.

### Recover only into a fresh worktree

First inspect current worktrees and preserve any newer changes. From this context
branch, the following prepares an independent review candidate, not a deployment:

```sh
checkpoint="$(git rev-parse --show-toplevel)/docs/handoffs/checkpoints/agent-hub-backend.patch"
git worktree list
git worktree add -b recovery/agent-hub ../nodus-agent-hub-recovery 5cec2dc0ccef27cf7886af652e841beb1063c0a0
cd ../nodus-agent-hub-recovery
git apply --check "$checkpoint"
git apply "$checkpoint"
```

Stop if the branch/destination exists or applicability fails. Do not use force,
reset a dirty checkout, or apply to `main` or installed directories. Compare each
restored file's SHA-256 and byte length with the manifest, then inspect/run tests.
Use a compatible test interpreter with aiohttp, `umask 0022`, and
`PYTHONDONTWRITEBYTECODE=1`. The three review findings and deployment gates in
[CURRENT_CONTEXT.md](../CURRENT_CONTEXT.md) still apply.

## Real-core probe archive

The `real-core-probe/` text copies preserve a parent verification experiment and
its failed attempts. `.py.txt` files are deliberately not test-discovered or
executable here. The launcher expects the audited host's reviewed bubblewrap and
hc paths; it must be adapted/reviewed before use elsewhere. It must never be aimed
at the production core or given real credentials.

Initial outcomes, not hidden successes:
- Actual CLI startup rejected supplementary groups as intended.
- Direct component probing reached real core/metadata/owner HTTP, but an assertion
  incorrectly demanded that coalesced overview polling display every transient
  status. The corrected script asserts retained activity transitions instead.
- No complete accepted post-fix component result is included in this checkpoint.

## Archive validation

Before pushing, the inherited experimental unit suites were rerun without
provider calls: **26 projection/sandbox tests passed in 5.714s**, and **32 smoke
harness tests passed in 2.206s**, with ResourceWarnings as errors.
`git apply --check` accepts the corrected backend patch against its baseline.
A disposable recovery then applied it and verified **all ten restored files**
byte-for-byte against the capture manifest. The 46 changed/added archive files
passed a credential-pattern scan; all 19 included JSON files parsed, and the
current handoff's local Markdown links resolved. Pattern scanning is not a
security guarantee. These checks do not establish production service/identity
or actual-agent success.
