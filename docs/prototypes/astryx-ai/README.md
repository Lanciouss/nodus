# Astryx-inspired Nodus AI mockup

Design draft for owner review, November 9, 2026. **Not application code, not a
working AI connector, not a production release.** All chats, requests, times,
activity and connection states are labeled synthetic sample data. Buttons change
this page's memory only. No provider, SSH, command execution, capture or scheduler
is connected. No real conversations, credentials or private images were accessed.

## Reference and direction

Downloaded `https://github.com/meta/astryx` into the separate references folder.
Pinned reference commit: `d7326d9e77dd78adeafaf6e790bc67b6d11371f1`.
No Astryx package, CLI, install script or downloaded application was run.

Inspected these reference files:

- `packages/cli/assets/templates/pages/ai-chat/page.tsx` and `template.doc.mjs`:
  mixed-content conversation with a contextual artifact panel, phone collapse.
- `packages/core/src/Chat/ChatLayout.tsx`: independently scrolling messages and
  an anchored composer, with space for the most recent message above it.
- `packages/core/src/Chat/ChatComposer.doc.mjs`: input/footer/attachment/send slots.
- `packages/core/src/Chat/ChatToolCalls.doc.mjs`: compact, collapsible tool output
  inside the originating message, explicitly distinguished running/finished state.

This is original HTML/CSS/JS informed by those patterns, not an Astryx component
installation or claim of library compatibility. The reference's MIT license is
included as `ASTRYX-LICENSE.txt`. Preserve notices if reference code is adopted.

## Owner refinements represented

- The prior stacked Conversations/Attention/Tools presentation was rejected.
  **Do not deploy that source candidate as an approved design.**
- Conversation-first workspace: machine-scoped inbox and active thread. Session,
  files, capture and policy details are available on demand rather than always
  competing with the conversation. Tablet/phone use a closable inbox drawer.
- Original Nodus mark, Geist fonts, five existing dark palettes and restrained
  ambient waves. The shell is illustrative; reuse the actual Nodus shared shell
  when porting, rather than replacing navigation across unrelated screens.
- Actual tool assets replace letter/generic placeholders: official Claude asset,
  official Codex extension icon, installed Hermes desktop app icon and official
  Herdr asset. Paths, source URLs and hashes are in `assets/logo-sources.json`.
  Brand artwork is unmodified and retains its original colors. No affiliation
  with these projects is implied by identifying their tools.
- Machine picker uses original-color Debian/Arch marks from the existing Nodus
  Simple Icons assets (CC0). Search, selected checkmark, keyboard arrows, Escape
  and device-specific sample sessions replace the native selector.
- Conversation search is a quiet full-width field aligned with the picker/list.
  Lists omit repeated snippet text; details and permission explanations move to
  the point of use. New connection recording starts off.
- Existing server sample chats illustrate previously permitted capture. The MSI
  sample instead has detected Claude with capture off, no imported history and
  a per-tool/device permission review. This is UI simulation, not server consent.
- Inline requests show scope/consequence and allow once/deny, never broad
  approval. Auto-confirm stays off; shell/file/external actions require review.
- Review scheduler mockup asks for a time and explains review before sending.
  No invented provider-reset detection or automatic continuation.

## Open and inspect

Serve this directory on loopback, for example with Python's static HTTP server.
Current local preview: `http://127.0.0.1:8104/`, temporary user service
`nodus-astryx-mockup.service` capped to four hours. Downloaded reference is at
`/home/your-user/Storage/Documents/PowerControl/references/astryx-2026-11-09`.
Do not run this static preview as the Nodus controller or deploy its sample state.

Try the machine picker, conversation search, Needs you filter, individual tools,
collapsible activity, session details, sample attachment, per-tool permission
dialog and review scheduler. Preview replies stay on this page. Reload resets
the draft; draft persistence is a production requirement, not implemented here.

## Verification within mockup scope

- `node --check preview.js` passes; no dependencies installed.
- Browser widths 375/768/1024/1440: no root horizontal overflow; logo assets load.
  At phone width, picker and conversation-search surfaces have identical widths.
- All five themes switch without image loading or root overflow failures. Logos
  keep their brand colors; reduced-motion disables the CSS motion.
- Search filters to the matching sample thread. Keyboard arrows/Enter select MSI,
  update the Arch icon, show only laptop samples and keep recording off. Escape
  closes the picker without closing its inbox. Mobile inbox has a close control;
  hidden chat content is inert while the drawer is open.
- Sample Claude capture dialog names tool/device, future messages/images and
  no history import. Cancel changes nothing. Its local map is not authorization.
- Native dialogs, inline request controls and mocked terminal preview never
  execute commands, call providers or read external/private files.
- Screenshots: `desktop.png`, `phone-inbox.png`, `phone-picker.png`, `phone-chat.png`.

Mockup design gate: Hard PASS for scoped layout/navigation/state evidence;
Purpose PASS for conversation-first Astryx anatomy and Nodus visual identity;
Liveliness PASS energy 1/rhythm 1/motion 2 with restrained transform/opacity;
Craft PASS for an inspected interactive **design draft** with declared simulation.
This is not a readiness verdict for production AI features or phone installation.

## After the owner accepts a design

Port the accepted AI surface additively into the existing Expo application using
its actual auth, navigation, themes, safe areas and motion. Do not overwrite the
working Devices, Schedules, Terminal or Settings flows. Any new dependency still
needs approval. Keep device/source/session provenance and advertise only tested
capabilities. Actual detection, history, replies/images, server-side capture
permission, provider usage and durable review scheduling remain separate work.
Herdr is one integration, alongside Hermes/Claude/Codex, not the source of truth.
