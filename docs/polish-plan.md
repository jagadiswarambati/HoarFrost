# Hoarfrost Polish Plan (`PROMPT_POLISH.md` — Phase 0)

> Created: 2026-12-20 IST before Phase 1 edits.  
> Conflict rule: `RULES.md` wins, except owner decisions **D1–D6** in `PROMPT_POLISH.md` section 1 which overrule `PROMPT_FRONTEND.md`.

---

## 1. Current Baseline Audit (before polish edits)

### Routes in `web/src/app/`
| Route | Current Role | Action in Polish Pass |
| --- | --- | --- |
| `/` | Home with slideshow, Pause button, 3-step cards, trust chips, Tonight preview | **Replace (Phase 1 / 3.4):** minimal full-bleed hero, no Pause button (finite slideshow), `"Try the demo"` + `"Log in"`, one sample band below fold with FAO link |
| `/tonight/` | Risk meter, hourly chart, what-if sliders, call player, checklist, crop suggestions | **Keep & refine (Phase 5 / 3.1):** preserve login-free demo path and all honesty labels; apply anti-slop spacing/radii/tabular numbers/dual theme tokens; link Analytics in header |
| `/trends/` | 14-night history strip & line chart | **Merge & redirect (Phase 5):** merge into `/analytics/` and turn `/trends/` into a clean redirect preserving `?hh=` |
| `/analytics/` | *(missing)* | **Add (Phase 2 / 3.3):** 14-night strip + line chart, 12-month stacked HIGH/WATCH SVG bar chart + table, plain-language pattern summary, Open-Meteo attribution |
| `/architecture/` | Generated SVG diagrams + text disclosures | **Upgrade (Phase 4 / 3.7):** 7-section judge explainer (problem, evening flow + AWS services, hex/contract architecture + build test metadata, AWS open source vs built/planned services, Well-Architected pillars, learning, honesty/limits), theme-legible diagrams |
| `/signup/`, `/login/` | *(missing; hidden `/signin/` link)* | **Add (Phase 3 / 3.5):** demo-mode only accounts storing `{name, signedInAt}` in `localStorage` (try/catch), optional unvalidated inputs |
| `/farms/` | Device-saved farms list & add form | **Retain (compatible):** keep accessible via header/sidebar or direct URL, styled with new theme tokens & anti-slop polish |
| `/advisor/` | Built-in rules & local Ollama Q&A | **Retain (compatible):** restyled with new tokens; accessible from `/tonight/` |
| `/styleguide/` | Token & component visual test page | **Update:** reflect `3.2` dark/light tokens and sidebar shell |

### Current `NAV_ITEMS` (`web/src/lib/navFlags.ts`)
- Top nav currently renders: `Home`, `Tonight`, `My farms`, `Trends`, `Advisor`, `How it works` (`Sign in` hidden).
- Header currently shows a snowflake `<svg>` logo glyph, `Farms` switcher, `LangToggle` (`EN | हिं`), `Menu` toggle, and horizontal links.

---

## 2. Removals, Additions & Planned File List

### Removed / Retired
- Remove `"How it works"` link, copy, and nav label everywhere (Header, Footer, Home hero, Tests) — keep `/architecture/` (`D2`).
- Remove logo `<svg>` glyph in header — keep wordmark `"Hoarfrost"` text only (`3.9`).
- Remove `"Pause slideshow"` / `"Play slideshow"` button on Home (`D2`), replacing with finite single-pass slideshow + hover/focus pause + static fallback (`ADR-0008`).
- Remove three-step cards (`"How it works in three steps"`), trust-chip strip (`Heuristic`, `Simulated call`, `Replay available`), and decorative `box-shadow` stacks / `999px` pill bloat / non-scrim gradients (`3.1`, `3.4`).
- Retire `Trends` standalone tab (replaced by `Analytics`, `/trends/` redirects to `/analytics/`).

### Planned Files
- **Docs & ADRs:**
  - `docs/polish-plan.md` (this plan + Phase 6 self-audit table)
  - `docs/adr/0008-polish-themes-finite-slideshow-and-demo-accounts.md`
  - `docs/accessibility.md` (WCAG 2.2.2 trade-off for finite slideshow, contrast pairs for both themes, sidebar keyboard/focus-trap notes)
  - `docs/contracts.md`, `docs/openapi.json`, `web/src/api/schema.d.ts`, `ARCHITECTURE.md`, `README.md`, `RULES.md`
- **Backend (Phase 2):**
  - `backend/src/hoarfrost/domain/analytics.py` (pure 12-month & 14-night aggregation, consecutive HIGH run, first/last frost dates, `this_winter_vs_last_pct`)
  - `backend/src/hoarfrost/adapters/open_meteo.py` (Open-Meteo Historical Archive API `https://archive-api.open-meteo.com/v1/archive` + forecast gap fill)
  - `backend/src/hoarfrost/domain/households.py` (`analytics` daily cap) & `backend/src/hoarfrost/ports/store.py` / `adapters/memory_store.py` / `adapters/dynamo_store.py` (monthly cache)
  - `backend/src/hoarfrost/handlers/api.py`, `template.yaml` (`GET /households/{id}/analytics?months=12`)
  - `backend/tests/unit/test_analytics_api.py`, `scripts/smoke.py` (`S21`)
  - `scripts/generate_build_meta.py` (writes `web/src/lib/buildMeta.json` from pytest/vitest/coverage/date so `/architecture/` never hand-types test counts)
- **Scripts & Governance:**
  - `scripts/contrast_check.py` (recomputes every fg/bg pair in **both** Dark `"night field"` and Light `"paper"` themes)
  - `scripts/anti_slop_audit.py` (checks banned phrases, purple hex ranges, forbidden `linear-gradient`)
- **Frontend:**
  - `web/src/app/globals.css`, `web/src/app/layout.tsx` (Source Serif 4 + Inter + Noto Sans Devanagari, no-flash theme script, 1120 px 12-col layout + sidebar shell)
  - `web/src/lib/theme.ts`, `web/src/lib/demoAuth.ts`, `web/src/lib/navFlags.ts`
  - `web/src/components/ui/ThemeToggle.tsx`, `SidebarShell.tsx` (expanded `240px` / collapsed `64px` desktop sidebar + `<1024px` focus-trapped drawer + top bar), `NavBar.tsx`, `Footer.tsx`
  - `web/src/components/HeroSlideshow.tsx` (finite 1-pass crossfade, stops on last frame, pauses on hover/focus)
  - `web/src/components/SampleReadingBand.tsx` + `web/src/app/page.tsx`
  - `web/src/components/MonthBarChart.tsx`, `web/src/app/analytics/` (`page.tsx`, `AnalyticsClient.tsx`)
  - `web/src/app/signup/`, `web/src/app/login/`
  - `web/src/app/architecture/` (`ArchitectureViewer.tsx`, theme-compatible diagrams)
  - `web/src/app/tonight/TonightClient.tsx` & `web/src/app/trends/page.tsx` (redirect)

---

## 3. Cut Order if Time Runs Short (`PROMPT_POLISH.md` Section 4)

**Never cut (mandatory core):**
1. Dark/light themes + anti-slop home (`3.1`, `3.2`, `3.4`)
2. Analytics (`/analytics/` with 14 nights + 12-month bars) + backend route (`3.3`)
3. Demo `/signup/` & `/login/` (`3.5`)
4. `/architecture/` explainer (`3.7`) + verification gate (`3.8`)

**Cut in order only if behind after 21:15 IST:**
1. Hindi templates for analytics summary sentences
2. `"this winter vs last"` (`this_winter_vs_last_pct`) comparison metric
3. Longest consecutive HIGH run prose sentence
4. Extra screenshots beyond Dark/Light home, Tonight, Analytics
5. Standalone 12-month HTML table below the bar chart (keeping the SVG chart + its built-in table toggle)

---

## 4. Phase 6 Anti-Slop Self-Audit (`3.1` checklist)

Verified automatically (`scripts/anti_slop_audit.py`, `scripts/contrast_check.py`, `scripts/verify_rules.py`, Playwright dual-theme `@axe-core/playwright`) and visually inspected from `docs/screenshots/*.png` (2026-12-20):

| Check | Result | Evidence |
| --- | --- | --- |
| Flat surfaces, `6px` radius, `1px` rules, no nested shadow stacks | PASS | `web/src/app/globals.css` (`--radius-card: 6px`, `--radius-ctrl: 6px`, zero decorative drop shadows) |
| Zero purple/violet hues | PASS | `scripts/anti_slop_audit.py`: `0 purple hexes` |
| Only 1 `linear-gradient` (`.hero-scrim` over photos) | PASS | `scripts/anti_slop_audit.py`: `1 scrim-only gradient` |
| Zero banned filler phrases or emoji in UI copy | PASS | `scripts/anti_slop_audit.py`: `0 banned phrases, 0 emoji` |
| Zero `"How it works"` links/copy remaining in UI | PASS | `Select-String` returned only `navFlags.ts` comment & negative test assertions |
| Dual themes (`dark` "night field" & `light` "paper") + no-flash pre-paint | PASS | `web/public/theme-init.js`, `41/41` WCAG checks (`contrast_check.py`), `docs/screenshots/*-{dark,light}.png` |
| Dual-theme axe (`0` serious/critical) across all routes | PASS | Playwright `10/10` passed in `36.0s` (dark & light on `/`, `/tonight/`, `/analytics/`, `/signup/`, `/login/`, `/architecture/`, `/styleguide/`) |
| `320px` viewport zero horizontal scroll | PASS | Verified on every tested route (`scrollWidth <= 321`) after removing mobile `.app-column` transition lag |
| Anti-slop home hero (no Pause button, no 3-step cards, no trust chips) | PASS | `home-dark.png` & `home-light.png`; `HeroSlideshow` finite 1-pass stops permanently on last photo |
| Dynamic left sidebar (`240px`/`64px` desktop, focus-trapped drawer `<1024px`) | PASS | E2E test verified desktop collapse persistence across reload + mobile drawer `Escape` focus return |
| Demo-mode `/signup/` & `/login/` store only `{name, signedInAt}` | PASS | `demoAuth.test.ts` + E2E verified email/password never written to `localStorage` |
| Known visual nit (non-blocking) | NOTE | `ThemeToggle` currently appears in both top bar and sidebar footer; `closed- room` typo in `ArchitectureViewer.tsx` line wrap — left untouched after screenshots to avoid churn |
| Amplify Hosting web deploy (`./scripts/deploy.sh web`) | BLOCKED (external) | AWS account `ap-south-1` Amplify app quota (`LimitExceededException`) occupied by existing `campuspilot` app (untouched) |
| Throttled mobile Lighthouse | NOT RUN | `lighthouse` CLI not installed in this local environment |
