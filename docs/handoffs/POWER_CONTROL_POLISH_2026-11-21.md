# Power Control visual polish

**November 21, 2026 · Design review**

The owner rejected the separate dashboard concept. Preserve the app’s existing device map, selected-device card, centered titles, logo, four navigation destinations, themes, ambient wave and radial device controls. Keep submenus as popups. Use Astryx for emphasis, spacing, and interaction behavior within the current design. AI work remains paused.

## Comparison

The comparison uses the AI-disabled web export of the existing app at reviewed source base `133f7ad5b1176b07f79fef127382b2a3f8d9436f`. Both versions run with the same isolated synthetic controller and device data. The proposed version loads temporary browser-only styles over that export. No production source, device data, routes, or power and notification behavior were changed.

- **Controls** keeps round buttons and the radial layout. Refresh is visually quieter. Schedules and Status & events separate through dark fill and shadow, with a low-emphasis edge.
- **Notifications** keeps the popup and delivery choices. Permission and test controls are grouped with their context. The footer keeps Done with a compact treatment. The same shell changes soften the other popups.
- **Motion** keeps existing map, dock and navigation effects. The proposal adds a short 9 px popup entrance and respects the operating system and app’s reduced-motion settings. The browser overlay retains the existing fade-out.

The review page runs on loopback port 8112 at `/review.html`, with Existing design and Proposed polish links and local side-by-side browser captures. Neither fixture can operate hardware or publish a notification.

## Verification

Chromium checks passed at 360, 390, 430, and 1280 px. Before and after showed the same Devices map and navigation labels. The radial controls retained a 56 px button size. The schedule popup and Notification controls opened and dismissed, and the delivery selection worked through the fixture. Reduced motion suppressed the proposed entrance effect. All preview requests stayed on loopback.

## Next step

Wait for the owner to approve the comparison or identify further adjustments. After approval, implement the changes through the app’s existing theme and control primitives, preserving current routes and behavior. Check all popup states, themes, focus restoration, touch targets, safe areas and reduced motion before considering any release. Use the existing route guard and power confirmation behavior. A Chromium preview does not establish iPhone or Android behavior.
