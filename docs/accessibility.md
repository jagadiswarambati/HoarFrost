# Accessibility Notes (`docs/accessibility.md`)

Hoarfrost targets **WCAG 2.2 AA** across both Dark (`night field`) and Light (`paper`) themes, plus low-bandwidth and Devanagari literacy requirements (`RULES.md` section 6).

## 1. Finite Hero Slideshow Trade-Off (WCAG 2.2 SC 2.2.2)

Per owner decision **D2** (`PROMPT_POLISH.md` section 1), the visible `"Pause slideshow / Play slideshow"` button was removed from the home hero. To mitigate moving content for users sensitive to motion:

- The slideshow is **finite**: it cross-fades once through the 5 photos (~6 s each) and **stops permanently on the final photo** (never loops indefinitely).
- Hovering with a pointer or moving keyboard focus inside the hero band pauses transitions immediately.
- Under `prefers-reduced-motion: reduce`, `navigator.connection.saveData === true`, or `2g`/`slow-2g` effective connection types, only Slide 1 is loaded with zero transitions or animation.

See [`docs/adr/0008-polish-themes-finite-slideshow-and-demo-accounts.md`](adr/0008-polish-themes-finite-slideshow-and-demo-accounts.md).

## 2. Theme Contrast (WCAG 1.4.3 / 1.4.11)

All foreground/background text pairs (`>= 4.5:1`), UI indicator/focus pairs (`>= 3.0:1`), and worst-case white text over the `>= 70%` dark hero scrim (`8.45:1` on `#4D4D4D`) are verified automatically by `python scripts/contrast_check.py` (41 checks across both Dark and Light palettes).

## 3. Navigation, Focus, and Keyboard Operation

- **Skip link:** First focusable element jumps straight to `#main-content`.
- **Dynamic left sidebar (`>= 1024 px`):** Collapse/expand toggle exposes `aria-expanded` and persists preference in `localStorage` (`try/catch`). Active route carries `aria-current="page"` with a left rule and bold text (not colour alone). Collapsed icons keep tooltips and `.sr-only` accessible names.
- **Mobile drawer (`< 1024 px`):** Menu button opens the sidebar as a drawer with a dim backdrop, traps keyboard focus inside while open, closes on `Escape` or backdrop click, and returns focus to the trigger button.
- **Focus rings:** Visible `3 px solid var(--cold)` outline with `2 px` offset in both themes.
- **Touch targets:** Minimum `44 × 44 px` on buttons, links, toggles, inputs, and form controls.

## 4. Charts, Tables, and Language

- Every SVG chart (`NightChart`, `TrendChart`, `MonthBarChart`, `SampleReadingBand`) has a descriptive `aria-label`, labelled axes with units, a threshold reference line where applicable, shape + letter + text markers (never colour alone), and a toggleable HTML `<table>` alternative.
- Hindi copy carries `lang="hi"` with `Noto Sans Devanagari` and `1.7` line height; English and Hindi transcripts appear side by side next to the audio player (never autoplay).
- Automated checks via `@axe-core/playwright` verify zero serious or critical violations across `/`, `/tonight/`, `/analytics/`, `/signup/`, `/login/`, `/architecture/`, `/farms/`, `/advisor/`, and `/styleguide/` in **both** Dark and Light themes.
