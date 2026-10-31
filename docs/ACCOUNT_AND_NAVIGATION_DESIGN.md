# Owner account and navigation

31 October 2026. Extend the existing dark glass interface, Geist typography, subtle edges and four-tab dock. Keep the logo-only intro. No sound or new animation dependency.

## Navigation

```text
New client                         Existing paired client
    │                                  │
    ├─ owner exists → Sign in          └─ Settings → Account
    └─ no owner → Create owner                 │
          │ fresh controller code             ├─ Create owner / Sign in
          │ username + password               └─ Signed in
          ▼                                        │
       Shared workspace ◄───────────────────────────┘
          │
          ├─ Devices → swipe card → Controls → device detail
          │                                  ├─ schedules → editor → return
          │                                  └─ terminal → connection review
          ├─ Terminal → up to four tabs → confirm before leaving live shells
          ├─ Schedule → device rule → review → save → return
          └─ Settings → Account / Appearance / Motion / Notifications
                         │
                         ├─ linked sessions → revoke one → confirmation
                         └─ sign out → confirmation → Sign in
```

Device controllers and targets are shared data; account sessions and SSH keys are not. Each controller owns its account and workspace. Additional controller origins still require their own authorization; this is not a global cloud identity service. Existing pairings remain valid until explicitly revoked.

## Account screens

```text
┌─────────────────────────────────┐
│ ‹ Settings       Account        │
│                                 │
│     [existing power mark]        │
│       Your private workspace    │
│                                 │
│ Username                        │
│ [                             ] │
│ Password                        │
│ [                             ] │
│ Controller code [setup only]    │
│ [                             ] │
│                                 │
│ [ Sign in / Create account    ] │
│ Recovery on the controller      │
└─────────────────────────────────┘
```

Signed-in Account shows username, workspace sync status, a refresh action, and revocable sessions. Show no password, token, private key, or terminal contents. Setup explains that the owner controls the controller and its configured laptop. Explicitly choose whether to import this client's saved devices; never replace an existing server workspace on login.

Design decisions: `rule/no-redundant-entry`, `rule/auth-allows-assistance`, `rule/cover-reachable-states`, `rule/error-states-recovery`, `rule/irreversible-action-safeguard`, `rule/navigation-vs-action`. Passwords accept paste/password managers. Loading preserves the layout; failed sign-in keeps the username, clears the password, and offers retry. Offline sign-in offers retry and does not invent a successful session. Conflicting device edits keep the draft and request refresh. A new browser receives the saved workspace after sign-in. Sign-out and revocation do not undo commands already sent.

## Motion

The Controls button can expand into the detail surface; Back reverses to the originating button if it is still a valid on-screen target. Account entry uses the same pattern. The dock stays directional and immediate. Form submission, switches, power confirmations and terminal keys retain their existing feedback.

Use a plain surface for the expanding shape, never stretched page text. Button text disappears with the source; destination content fades in as the surface expands. Entry around 300 ms, exit around 220 ms, `cubic-bezier(0.4, 0, 0.2, 1)`. Navigation itself is immediate, overlays never intercept input, and rapid navigation cancels old decoration. Reduced motion uses an immediate state change. Missing/off-screen origins, resize, and direct links use ordinary navigation.

OS marks retain fixed brand colors in every theme. Lens lighting, selection glow, connecting lines and status dots continue to use the selected theme. The iOS standalone status-area declaration is added without changing ordinary Safari browser chrome; physical-phone appearance remains an acceptance check.
