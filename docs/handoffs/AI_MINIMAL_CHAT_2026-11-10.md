# Minimal AI UI and public snapshot continuation

Read the current context and [orchestrator Step 1 audit](ORCHESTRATOR_STEP1_AUDIT_2026-11-10.md)
first. The owner has now requested an audit-only orchestrator Step 1, with
confirmation required before every subsequent step. Implementation is paused.

## Completed before the orchestrator request

- Minimal Chats/Providers/Reviews workspace; optional explanations moved into
  closed help surfaces. Real permission/review error and confirmation flows kept.
- Circular add button above the dock; data-driven conversation/provider choice.
  Auto mode honestly says discovery is unavailable and refreshes registrations.
  Multiple Hermes registrations are selected explicitly, never silently first.
- Explicit local conversation preview: synthetic images, image viewer, attachment
  picker, bounded local messages, working timer/updates, replay and cancellation.
  No provider/network/photo/storage access from this component.
- Removed duplicate Account/body, terminal connection-card, Reviews and recording
  headings. Account now has a single state-specific top title and its back arrow.
- Conversation has one accessible header with a 33% opaque themed fill. Attach,
  input and Send are 48px with equal vertical centers. Geometry checked at375,
  768,1024,1440; no horizontal document overflow in those measured states.
- Root chat entry reuses existing reduced-motion-aware motion. Timer stops ticking
  while hidden/unfocused and cleans up on exit; catches up by elapsed wall time.

These changes passed100 frontend tests, TypeScript, scoped lint and feature-on
export. Feature-off export passed before the last semantic/alignment-only change;
final CI against both flags remains a follow-up. Independent reviewer accepted
the scoped increment. Not deployed, merged, released or installed on a phone.
Browser evidence is under `evidence/ai-minimal-chat/`; only synthetic data.

## Overlay prompt: unfinished Step 1 foundation

The owner then requested two shared components, Menu/Modal, three named type roles,
and actual500/600/700 fonts. No screen migration allowed in Step 1. New unused
drafts are `src/components/overlays/{menu,modal,overlay-model,overlay-runtime}` and
`src/theme/overlay-type.ts`. Medium/Bold assets are official Geist static fonts;
the existing Semibold hash matches the same pinned upstream source.

Foundation is **WIP, unaccepted, not wired into screens**. TypeScript passes at
the last check; scoped lint currently rejects a PanResponder/ref callback pattern
and warns about a missing effect dependency. Independent review also found:

1. Submenu replacement must move keyboard focus into the new panel page.
2. Closing controls must reject keyboard activation during exit, not only pointers.
3. Pending selection must be canceled when another overlay takes ownership.

Do not fix/wire these during the new audit-only orchestrator step. After owner
approval to resume foundation, add focused lifecycle/focus tests, close findings,
then wire composer in its Step 2. Its Step 3 requires a full overlay/thin-weight
inventory and explicit approval before converting each screen. Unsupported
camera, file, plugin and web-search sources must not appear as fake menu actions.

## Security/public preparation

GitHub remains private. Remote scan covered8heads+7tags,58reachable commits,
665unique blobs:617text blobs scanned,48PNG/JPG/TTF blobs excluded from text scan.
No live API key/private key/JWT/auth store was identified. Credential candidates
were synthetic tests or autocomplete metadata. This is a bounded pattern/manual
review, not a guarantee that arbitrary secrets cannot exist.

Confirmed privacy blockers: personal-provider author/committer email in48remote
commits;12other non-noreply identities overlap. Documentation/history has personal
home paths. GitHub secret-alert API was unavailable, not an all-clear. Legacy
release asset contents, issues/logs and image pixels were not comprehensively
reviewed. Do not make this old repo public or rewrite its history automatically.

The owner approved a **separate clean public snapshot, retaining the private
archive**. A standalone copy has been prepared locally with no .git,102excluded
paths, portable installer baseline fixture and sanitized docs.15installer tests
pass in networkless isolation;69Python files parse. Its scan found no strong
credential/home/email/private-tailnet matches; weak matches classify as fixtures.
No public remote/release was created. Snapshot requires final refresh/scan/build:
it captured the overlay drafts mid-edit and is not release-ready.

Publication gates: missing project-wide LICENSE decision; provenance/license for
required BoldFrame fonts not verified; binary/OCR review incomplete. Existing
third-party font licenses were preserved. Never invent a project license.

## Recovery and next work

- Local source branch: `feature/ai-minimal-chat-2026-11-10`, based on3a8a3f3.
  Existing `origin` is a Debian checkpoint, not GitHub. Preserve all worktrees.
- Last remotely accepted frontend context: `work/ai-supported-flows-2026-11-09`
  at e69b2614b4855a0c35e2b56329df5255d91a01d9. Main unchanged.
- A private documentation/recovery branch may archive the new WIP without applying
  it to remote runtime source. Follow its checkpoint manifest; do not auto-apply.
- Local preview uses an isolated fixture on loopback8107, build entry
  68f9bce9951fd87b69962fc343f063d6. Restart invalidates its disposable owner token;
  visit `/__preview__` and choose Enter AI preview. Never request real codes for it.
- Exact machine-local worktree/snapshot/build paths and transient unit names are
  in the external resume pointer, intentionally not copied into public material.
- Current next step is report Step 1 audit and WAIT. No Herdr research or
  orchestrator implementation until the owner confirms Step 2. No actual model
  calls, service install, production/phone deployment or physical power tests.
