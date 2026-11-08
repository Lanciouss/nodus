# Required agent handoff and GitHub context policy

This is the owner's standing instruction for **all agents working on Nodus**,
including Codex, Hermes/Astra, other coding agents and their delegated workers.
It applies to substantive implementation, investigation, review and recovery work.
A later explicit owner restriction (for example, local-only or no push) overrides
this default. Repository instructions do not override higher-priority safety rules.

## Before work

1. Read `AGENTS.md`, `NODUS_AGENT_CONTEXT.md`, `CONTRIBUTING.md`, the current handoff
   under `docs/handoffs/`, and the task's specification.
2. Inspect the actual branch/HEAD, dirty files, other worktrees and active editors.
   Distinguish the original app, experimental code, development drafts and deployed
   runtime. Do not overwrite another agent's work or assume `main` is the newest
   source or the selected installed web release.
3. Record the current authorization boundary: source work is not permission to
   change production, spend on inference, merge branches or implement rejected UI.

## Before declaring a substantive task or milestone finished

**Update, commit and push the sanitized project context to GitHub.** Do not leave
important decisions and recovery information only in chat or local agent memory.

The handoff must let another agent continue without replaying the conversation:

- Goal, current scope and owner decisions, including rejected approaches.
- Implemented versus tested versus reviewed versus deployed status.
- Current branch/base revision and relevant files, commits and artifact references.
- Exact test commands/results, failures, review findings and unresolved blockers.
- Known risks, unsupported features, open acceptance gates and approval limits.
- Precise next steps, safe setup/disable/rollback information where relevant.

Keep stable decisions and verified capabilities concise in `NODUS_AGENT_CONTEXT.md`.
Put detailed results and volatile progress under `docs/handoffs/`; maintain a clear
current entry point or link to the latest handoff. Retain historical evidence with
its original scope/date, and explicitly identify what later results supersede.
Never relabel a partial test, fixture, failed run or subagent self-report as success.

## Git and review rules

- Work on an appropriate feature/context branch. Commit only intended scoped files.
- Preserve relevant reviewed experimental history and safe evidence when needed
  for recovery. Do not blindly stage the entire home directory or workspace.
- Run applicable checks and independent review before accepting implementation.
  If code is unfinished or unreviewed, label it WIP. A non-applied recovery patch
  may preserve it with base revision and per-file hashes; verify restoration.
  Archiving a draft is not accepting, merging or deploying it.
- Push the working/context branch using the already authorized repository account.
  **Do not merge to `main`, force-push, rewrite shared history, trigger releases,
  restart services or deploy without separate explicit authorization.**
- Read back the exact remote ref and important changed files. A successful local
  commit or a push command alone is not verification. Report branch, commit and
  a usable GitHub handoff link; say clearly what remains local or unpushed.
- If authentication, network, permissions or an owner restriction prevents the
  push, preserve an allowed local handoff and report the blocker honestly. Never
  print/request secrets in chat or falsely claim the remote context is updated.

## Delegated and parallel agents

Every worker must return its scope, changed files, actual test results, remaining
issues and handoff deltas to the coordinating agent. The coordinator verifies and
consolidates these into the project docs and owns the final commit/push. Workers
must not race to rewrite shared handoffs, stage others' edits, close parent tasks,
or push/merge unless explicitly assigned that responsibility.

## Secrets and excluded data

Never commit provider keys, bearer tokens, pairing codes, auth stores, `.env`
contents, SSH private keys, private terminal history/screens, raw chat/delegation
transcripts, private phone/contact data or installed runtime state. Use bounded,
sanitary evidence and file/commit references rather than full conversation dumps.
Inspect diffs and scan for accidental credentials before pushing; automated
pattern scanning is helpful but is not a security guarantee.

## Project-specific approval boundaries

- Preserve the working Nodus device dashboard and its existing design.
- The previous Agent Hub redesign was rejected. Do not resume or copy it.
- Inspect the actual populated interface before proposing an additive replacement;
  obtain explicit approval for the visible proposal before frontend implementation.
- Keep Agent Hub read-only/default-disabled until later capabilities are separately
  authorized and tested. Show unsupported/unreported states as Unknown.
- Production provisioning, service identity, resource/rollback testing, Windows
  continuity, new inference spending and external notifications remain separate
  acceptance/approval gates, not implications of a successful context push.
