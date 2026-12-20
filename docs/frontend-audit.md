# Frontend Audit (Layer F0 Baseline)

- **Date:** 2026-12-20
- **Branch/HEAD:** `main` (`d1b81f9`)
- **Framework:** Next.js `16.5.3` (Turbopack, `output: "export"`, `trailingSlash: true`), React `19.3.1`, TypeScript `5.9.3` (`strict: true`).
- **Styling approach:** Single global stylesheet `web/src/app/globals.css` with CSS custom properties (no Tailwind, no CSS-in-JS runtime). Self-hosted fonts via `next/font/google` (`Noto_Sans_Devanagari` only; `Inter` to be added in F0).

## 1. Existing Routes (`web/src/app/`)

| Route | File | Type | Purpose |
| --- | --- | --- | --- |
| `/` | `src/app/page.tsx` | Static client component | Judge path: pitch, heuristic notice, `"Try the demo"` CTA |
| `/tonight/` | `src/app/tonight/page.tsx` + `TonightClient.tsx` | Static (`<Suspense>` for `useSearchParams`) | Household profile, forecast numbers, data-mode/call-time selectors, replay banner, module cards, simulated call player, action checklist |
| `/architecture/` | `src/app/architecture/page.tsx` | Static | 6 committed SVGs generated from `ARCHITECTURE.md` with text alternatives and error fallback |

*Missing before F0:* `/styleguide/`, custom `not-found.tsx`, `error.tsx`, `<noscript>` fallback.

## 2. Existing Components (`web/src/components/`)

| Component | Reuse plan in F0–F10 |
| --- | --- |
| `RiskBadge.tsx` | Reuse as the core risk indicator (text + geometric symbol + colour); align colours with section 2.2 tokens (`--low`, `--watch`, `--high`). |
| `ProfileCard.tsx` | Reuse; inherits opaque `--night-800` card tokens. |
| `TonightPanel.tsx` | Reuse in F0; redesigned around `Meter` + `NightChart` + what-if slider in F2. |
| `ModuleCard.tsx` | Reuse; keeps livestock & heater sources and `"Action needed"` non-frost badge. |
| `CallPlayer.tsx` | Reuse; visible Hindi/English transcripts, no autoplay, audio error fallback. |
| `ActionChecklist.tsx` | Reuse; optimistic confirm + rollback on `409`, `aria-live`, focus retention. |
| `ReplayBanner.tsx` | Reuse; persistent `role="status"` dashed border banner for replay mode. |
| `ArchitectureViewer.tsx` | Reuse; inherits dark surface tokens cleanly. |

## 3. API Client (`web/src/lib/`)

- `src/lib/api.ts`: typed `fetch` wrapper reading `NEXT_PUBLIC_API_BASE` at build time (zero SDK dependencies). Functions: `createHousehold`, `getHousehold`, `getTonight(id, scenario, kind)`, `listScenarios`, `runEveningCall(id, kind, scenario)`, `confirmAction(id, actionId, status)`.
- `src/lib/format.ts`: `Asia/Kolkata` IST formatting, numeric formatting (`°C`, `%`, `m/s`), plain `"why"` sentence builder.
- `src/api/schema.d.ts`: auto-generated from `docs/openapi.json` via `openapi-typescript`.

## 4. Existing Tests

- **Unit / Component (Vitest + Testing Library, 5 files, 14 tests passing):**
  - `src/app/page.test.tsx` (3 tests)
  - `src/components/Tonight.test.tsx` (6 tests)
  - `src/components/ActionChecklist.test.tsx` (2 tests)
  - `src/components/ModuleCard.test.tsx` (1 test)
  - `src/components/ArchitectureViewer.test.tsx` (2 tests)
- **E2E / Accessibility (Playwright + `@axe-core/playwright`, 1 spec, 2 tests passing):**
  - `e2e/main.spec.ts`: judge path (`/` -> `/tonight/` live & replay 8 PM -> checklist -> axe + 320px), `/architecture/` (6 SVGs loaded, alt text, `"Text version"` toggles, axe + 320px).

## 5. Pre-F0 Bundle Sizes (`web/out/`, measured gzipped JS chunks)

Baseline recorded in `docs/adr/0006-web-bundle-size.md` and `PROMPT_FRONTEND.md` FR-14:

| Route | Initial JS (gzip) | Notes |
| --- | --- | --- |
| `/` | `176.6 KB` | Next.js 16 + React 19 baseline runtime |
| `/tonight/` | `180.4 KB` | Includes L8–L10 components |
| `/architecture/` | `175.7 KB` | Code-split; zero Mermaid bundled |

*Budget rule (FR-14):* `/` and `/tonight/` must not exceed the ADR 0006 baseline (~`176.6 KB` and `180.4 KB` gzip); new routes remain code-split.

## 6. F0 Additions

- **Tokens & fonts:** `"dusk to dawn"` dark night palette (`--night-900`, opaque `--night-800`, `--night-700`, `--text`, `--muted`, `--frost`, `--low`, `--watch`, `--high`, `--on-frost`), `Inter` + `Noto Sans Devanagari` via `next/font/google`.
- **Reusable primitives (`src/components/ui/`):** `Button`, `Card`, `Badge`, `Chip`, `Stat`, `Meter`, `Toast`, `Skeleton`, `EmptyState`, `ErrorState`, `Field`, `LangToggle`, `PhotoCredit`, `NavBar`, `Footer`.
- **Navigation flags (`src/lib/navFlags.ts`):** single file hiding links for unbuilt routes (`Trends`, `Advisor`, `Sign in`) until their layers land.
- **Resilience routes:** `<noscript>` message in `layout.tsx`, `src/app/error.tsx`, `src/app/not-found.tsx`, and unlinked `/styleguide/` page.
- **Contrast gate:** `scripts/contrast_check.py` wired into `make check`.

## 7. F1 Measurements (Hero Slideshow & Photography)

### Optimised WebP Image Sizes (`scripts/optimize_images.py`, quality 72, metadata stripped)

| Slide | `1280w` WebP | `640w` WebP | Limit (`FR-2`) |
| --- | --- | --- | --- |
| `01-hill-crops` (eager LCP candidate) | `170.8 KB` | `44.8 KB` | `<= 200 KB` (PASS) |
| `02-farmers-rice` (idle) | `142.1 KB` | `41.3 KB` | `<= 200 KB` (PASS) |
| `03-farmers-field` (idle) | `81.3 KB` | `27.5 KB` | `<= 200 KB` (PASS) |
| `04-potatoes` (idle) | `82.3 KB` | `30.7 KB` | `<= 200 KB` (PASS) |
| `05-fog-tree` (idle) | `37.4 KB` | `13.1 KB` | `<= 200 KB` (PASS) |
| **Total (all 5 slides)** | **`513.9 KB`** | **`157.4 KB`** | Only slide 1 loads eagerly |

### Post-F1 Initial JS Gzip Sizes (`web/out/`)

| Route | Initial JS (gzip) | Notes |
| --- | --- | --- |
| `/` | `180.8 KB` | Includes `HeroSlideshow` + 3-step / preview / FAO cards + shared F0 shell |
| `/tonight/` | `181.9 KB` | Unchanged from F0 (`181.8 KB`) |
| `/architecture/` | `177.1 KB` | Unchanged from F0 |
| `/styleguide/` | `176.2 KB` | Unchanged from F0 |

### Lighthouse Note (H-10 Honesty)

`lighthouse` CLI is not installed in the local environment, so throttled-mobile LCP and CLS numbers are **not** fabricated here. Targets to verify in Chrome DevTools / Lighthouse after Amplify deploy (H2): `LCP <= 2.5 s`, `CLS <= 0.05`.

