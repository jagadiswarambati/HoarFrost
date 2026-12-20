# ADR-0008: Dual Themes, Finite Slideshow (WCAG 2.2.2), and Demo-Only Accounts

- **Status:** Accepted
- **Date:** 2026-12-20
- **Deciders:** Product Owner (`PROMPT_POLISH.md` D1–D6) & Lead Engineer

## Context

`PROMPT_POLISH.md` introduces owner decisions D2–D6 that override earlier `PROMPT_FRONTEND.md` rules:
1. Removing the visible `Pause/Play` button from the home hero (`D2`) while remaining honest about WCAG 2.2 SC 2.2.2 (Pause, Stop, Hide).
2. Adding Dark (`#14181B` night field) and Light (`#F6F3EC` warm paper) themes (`D4`) defaulting to OS `prefers-color-scheme` with no flash of wrong theme on initial paint.
3. Adding `/signup/` and `/login/` demo pages (`D3`) without Amazon Cognito or backend authentication.

## Decisions

1. **Finite slideshow instead of Pause button:** The 5 background hero photos cross-fade once (~6 s per slide, 4 transitions total) and **stop permanently on the final slide**. It never loops indefinitely, pauses immediately on mouse hover or keyboard focus inside the hero band, and shows only the single still Slide 1 image with zero animation under `prefers-reduced-motion: reduce`, `navigator.connection.saveData === true`, or `2g`/`slow-2g` connections. Because the owner requested removing the Pause button (`D2`), this WCAG 2.2.2 trade-off is documented here and in `docs/accessibility.md`.
2. **Pre-paint theme script + `data-theme`:** An inline synchronous script in `web/src/app/layout.tsx` `<head>` reads `localStorage.getItem("hoarfrost.theme.v1")` (wrapped in `try/catch`), falls back to `window.matchMedia("(prefers-color-scheme: light)")`, and sets `document.documentElement.dataset.theme` (`"dark"` or `"light"`) before first paint. Both palettes are contrast-verified in `scripts/contrast_check.py`.
3. **Demo-only `/signup/` and `/login/`:** Form fields accept any text (including empty) with no `required` or format checks. Submitting stores only `{name: typedName || "Guest", signedInAt}` in `localStorage` under `hoarfrost.demo_auth.v1` (with in-memory fallback), never persists email or password, and displays a visible `"Demo mode: type anything and press the button."` disclaimer. Real production auth would follow the Cognito + API Gateway JWT authorizer architecture already documented in `PROMPT_FRONTEND.md` F6b.

## Consequences

- Zero auth backend routes, secrets, or Cognito pools needed for the hackathon submission while giving judges a realistic multi-page navigation shell.
- The finite 1-pass slideshow preserves clean hero composition without an extra control, while still respecting reduced motion and low-bandwidth users.
