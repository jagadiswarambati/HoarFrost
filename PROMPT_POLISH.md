# PROMPT_POLISH.md: one-shot polish and analytics pass (paste the block in section 2 into your coding agent)

Written Sunday 20 Dec 2026, 19:07 IST. Submission closes midnight IST.
**Time box:** build until 21:15, audit until 21:45, video and form by 22:30. If a task is not done at 21:15, cut it in the order given in section 4. Never leave the live site broken: deploy only a green `make check`.

`RULES.md` still wins on any conflict. Exceptions requested by the owner are listed in section 1 and overrule `PROMPT_FRONTEND.md`.

---

## 1. Owner decisions (these overrule earlier files)

| # | Decision | Note for the agent |
| --- | --- | --- |
| D1 | New **Analytics** tab: previous nights and a 12-month trend | Real data only, see section 3.3 |
| D2 | **Remove the Pause/Play slideshow button** and remove the "How it works" link, section and nav item, plus the trust-chip row and any other filler on the home page | `/architecture/` stays and becomes the single explanatory page (section 3.7) |
| D3 | **Only two account pages: Sign up and Log in.** They accept anything. | The page must say, in plain words: "Demo mode: type anything and press the button." It is not real security and must never claim to be. No Cognito. |
| D4 | **Light and dark themes** with a toggle, defaulting to the system setting | No purple, no blue-to-purple gradient anywhere, in either theme |
| D5 | Must **not look AI-generated** | Section 3.1 is a checklist the agent must obey and self-audit |
| D6 | **Dynamic left sidebar** for the tabs instead of a top nav | Section 3.9 |

Accessibility trade-off to state in `docs/accessibility.md`: moving content that starts automatically and lasts more than 5 seconds should be pausable (WCAG 2.2.2). With the button removed, the slideshow must be **finite**: it cross-fades once through the photos (about 6 s each), then **stops on the last photo** and never loops; it also stops on hover or keyboard focus inside the hero, and is a single still image under `prefers-reduced-motion`, Save-Data or slow connections. Record this decision in `docs/adr/`.

---

## 2. THE PROMPT (paste everything inside the fence)

````text
You are the principal engineer and product designer finishing "Hoarfrost", a cold-night frost action agent for
farming households in India, for a hackathon judged by AWS-literate reviewers. You have about two hours. Work
autonomously through the phases below without asking questions. Make sensible decisions and record them in a
short docs/adr entry. Do not stop between phases except for a failing check you cannot fix in two attempts.

ROLE: AWS Amplify Hosting frontend engineer and serverless Python engineer, WCAG 2.2 AA specialist. Decide by
Performance Efficiency, Security, Reliability and Accessibility first. RULES.md wins on conflicts, except the
owner decisions D1 to D5 in PROMPT_POLISH.md section 1, which overrule PROMPT_FRONTEND.md.

READ FIRST: RULES.md, ARCHITECTURE.md, DEPLOY.md, PROMPT_FRONTEND.md, PROMPT_POLISH.md (all of it), docs/adr,
then inspect web/ and backend/. Reuse everything that works. Do not rewrite the API client, the risk engine, or
the deploy scripts. Never expose or ask for AWS secrets; use the existing CLI profile; do not deploy
automatically except through ./scripts/deploy.sh after make check is green; never touch CampusPilot resources.

PHASE 0 (10 min). Write docs/polish-plan.md: current routes and nav items, what will be removed, what will be
added, the file list, the cut order. Then run make check to confirm a green baseline.

PHASE 1: DESIGN SYSTEM, THEMES, ANTI-SLOP (35 min). Obey PROMPT_POLISH.md sections 3.1 and 3.2 exactly.
 - CSS variables for both themes with the exact tokens in 3.2; data-theme on <html>; a no-flash inline script
   that sets the theme before paint from localStorage, else prefers-color-scheme; a ThemeToggle in the header
   (button with aria-pressed and an accessible name, not an icon alone).
 - Rebuild header and footer: wordmark "Hoarfrost" (text, no logo glyph), navigation moves to the dynamic left sidebar of section 3.9 (Tonight, Analytics, Architecture, then Log in and
   Sign up); the top bar keeps only the wordmark, the theme toggle and the sidebar toggle. Remove How it works everywhere (nav, hero, footer,
   routes, sitemap, tests). Keep /architecture/.
 - Replace the home hero per 3.4. Remove the Pause/Play button; implement the finite slideshow rules in
   section 1. Remove the three-step cards, trust chips and any decorative icon rows.
 - scripts/contrast_check.py must be updated for both themes and pass.

PHASE 2: ANALYTICS (50 min). Build PROMPT_POLISH.md section 3.3 end to end: backend route, tests, contract,
OpenAPI, generated types, page, states, tests. Deploy backend and web when green.

PHASE 3: DEMO ACCOUNT PAGES (15 min). Build section 3.5: /signup/ and /login/ only.

PHASE 4: ARCHITECTURE PAGE AS THE EXPLAINER (20 min). Build section 3.7.

PHASE 5: TONIGHT AND TRENDS CLEAN-UP (15 min). Apply 3.1 to the existing /tonight/ page and either merge the
old /trends/ page into Analytics (preferred, with a redirect) or delete it. Keep the demo path login-free.

PHASE 6: VERIFY AND DEPLOY (25 min). Section 3.8 in full. Then ./scripts/deploy.sh web and verify the live URL.

At the end print: a table of the owner decisions D1 to D5 with PASS or FAIL and evidence; Lighthouse mobile
numbers; axe results per page and theme; bundle sizes against the ADR 0006 baseline; the list of things cut;
the live URL; the commit hash. Be honest about anything not verified.
````

---

## 3. Specification the prompt refers to

### 3.1 Anti-slop rules (a self-audit checklist the agent must pass)

The site must read as a serious tool built by someone who knows farming weather, not a template. Rules:

1. **No gradients as decoration.** The only gradient allowed is the dark scrim that keeps text readable over a photo. No purple, violet, indigo-to-pink, or neon glow anywhere. No glassmorphism, no blurred blobs, no glowing borders.
2. **No emoji, no stock icon rows, no "feature cards in threes".** Icons only where they carry meaning (risk level), and always with text.
3. **Copy is specific and plain.** Numbers, units, places, times. Ban these phrases: "seamless", "empower", "revolutionize", "cutting-edge", "unlock", "supercharge", "next-generation", "leverage", "your intelligent companion", "harness". Headlines state a fact or an action ("Frost likely at 04:00. Cover the potatoes.").
4. **Restraint.** One accent colour per theme, used for the single primary action and for data emphasis. Maximum two font families. Generous whitespace, left-aligned text, a 12-column grid with a 1120 px max content width, consistent 8 px spacing scale. Cards only where content is genuinely grouped; prefer rules (1 px lines) and whitespace over boxed everything. Radius 6 px (not pill-shaped everything), no drop-shadow stacks.
5. **Data first.** Every chart has labelled axes, units, a threshold line where relevant, direct labels instead of legends where possible, a table alternative, and a one-sentence plain-language takeaway computed from the numbers.
6. **Honest micro-copy** (RULES H-1 to H-10 still apply): heuristic notice, simulated call label, replay badge, "recomputed from model data, not sensor readings".
7. **Typography.** Headlines in a serif display face for character (self-hosted via next/font; use "Source Serif 4" or "Fraunces"), body and UI in Inter, Hindi in Noto Sans Devanagari. Tabular figures (`font-variant-numeric: tabular-nums`) for all numbers. Body 16 px, line height 1.55 (Hindi 1.7).
8. **Motion.** Only the hero cross-fade and 150 ms colour/opacity transitions. Nothing bounces, floats, or pulses. Reduced motion removes all of it.
9. **Self-audit step.** Before finishing, read every page in both themes and list any violation of 1 to 8 in docs/polish-plan.md, then fix it.

### 3.2 Theme tokens (contrast measured, WCAG ratios)

| Token | Dark ("night field") | Light ("paper") |
| --- | --- | --- |
| `--bg` | `#14181B` | `#F6F3EC` |
| `--surface` | `#1C2226` | `#FFFFFF` |
| `--line` | `#2E383E` | `#D9D3C7` |
| `--text` | `#E9E6DF` (14.3 on bg) | `#1B2428` (14.3 on bg) |
| `--muted` | `#A9B3B8` (8.4) | `#56626A` (5.7) |
| `--accent` (primary action, emphasis) | `#E0A94A` amber (8.5); button text `#14181B` | `#8A5A00` ochre (5.4); button text `#FFFFFF` (5.9) |
| `--cold` (temperature line, frost) | `#7FC4D6` (9.2) | `#0B5C75` (6.8) |
| `--ok` | `#8FBF8F` (8.5) | `#2F6B3A` (5.8) |
| `--watch` | use `--accent` | use `--accent` |
| `--high` | `#F08A7A` (7.3) | `#B3362A` (5.5) |

Dark is warm graphite with amber and a cool slate-teal for temperatures; light is warm paper with ochre, deep teal and brick red. These are different palettes on purpose, not an inversion. Risk is always text + shape + colour. Text containers are opaque. Focus ring 3 px `--cold`, 2 px offset, visible in both themes. Hero text sits only over the dark scrim (white text on at least 70 % scrim).

### 3.3 Analytics (the new tab, `/analytics/`)

**Purpose.** Answer three questions for this household: *How cold were the last nights? How does this winter compare with the pattern of the past year? How often did frost reach our crop's threshold?*

**Data (no invented numbers).**
- **Previous nights (last 14):** the existing history logic (stored assessments, otherwise recomputed).
- **Year trend (last 12 months):** recompute daily minimum conditions with the same risk engine from Open-Meteo **historical** data. Verify in the official Open-Meteo docs the historical weather (archive) endpoint, its date range, the hourly variable names for temperature, cloud cover and wind speed, units, and any rate limits; do not guess parameters. Aggregate per night, then per calendar month: count of nights at or below the crop threshold (HIGH), count in WATCH, coldest night and its date, mean minimum ground estimate. Cache per location and month (a closed past month never changes, so cache it for a long time; the current month for a short time). If the source fails, return what exists plus a note.
- Everything is labelled: "Recomputed from model data with the same rules used tonight, not sensor readings." Never claim crop losses or savings.

**Backend (contract first; docs/contracts.md, OpenAPI, generated TS types).**
- `GET /households/{id}/analytics?months=12` (months integer 1 to 12, default 12; reject others with the error model). Response: `{ "nights": [...last 14 like history...], "months": [{"month":"2026-01","nights_high":int,"nights_watch":int,"nights_total":int,"coldest_c":float,"coldest_date":"2026-01-14","mean_min_ground_c":float}], "summary": {"high_nights_12m":int,"worst_month":"2026-01"|null,"coldest_c":float|null,"coldest_date":str|null,"this_winter_vs_last_pct":float|null}, "threshold_c":float, "crop":str, "data_source":"recomputed", "note":str }`. Compute `this_winter_vs_last_pct` only when both periods have at least 60 nights; otherwise null, never divide by zero.
- Pure functions in the domain layer for the aggregation (unit-tested with fixed fixtures: empty, partial month, leap day, all-LOW, all-HIGH, missing hours, determinism). Respect household TTL and the daily caps. Metric `AnalyticsRequests`. Smoke step S21: demo household returns 12 month rows (or fewer with a note), `months=0` and `months=13` return 400.

**Frontend (`/analytics/`, lazy-loaded, own chunk at most 120 KB gzip).** Layout from top:
1. Page title "Analytics" and one computed sentence in a serif headline, e.g. "11 nights reached frost risk for potatoes in the last 12 months; January was worst." (English and Hindi templates.)
2. **Last 14 nights:** a compact row of 14 vertical marks (a heat strip) where each mark has shape and letter (H, W, L), date, and minimum temperature on focus or hover; beneath it a line chart of ground estimate against the dashed threshold line. Table toggle.
3. **12-month view:** a bar chart of HIGH nights per month with WATCH as a lighter stacked segment; direct value labels; the worst month highlighted; table toggle. Below it a small table: month, HIGH, WATCH, coldest night (date), mean minimum.
4. **Reading the pattern:** two or three plain sentences generated from the numbers (never from an AI), for example the first and last frost-risk dates observed in the window and the longest run of consecutive HIGH nights.
5. A footnote with the data-source notice and a link to the Open-Meteo source.
States: skeleton, empty (new household or fewer than 3 nights), error with retry, offline notice, partial-data note. Charts are hand-written SVG, no chart library, keyboard focusable marks, accessible names, reduced-motion safe, both themes, 320 px width without clipping (horizontal scroll only inside the chart area).

### 3.4 Home page (no filler)

Full-viewport photo (the credited photos already in `web/public/bg/`, per FR-1 and FR-4; footer credit line stays) with the dark scrim. Content, left-aligned, nothing else:
- Headline (serif): "Know tonight's frost risk before dusk." with the Hindi line under it (flagged `reviewed:false`).
- One sentence: what it does, in plain words, with the heuristic notice as small text.
- One primary button "Try the demo" (creates the demo household exactly as today) and one text link "Log in".
Below the fold: a single band showing a real, labelled **sample** reading (numbers, a mini night chart) and one line explaining clear, calm nights get coldest, with the FAO source link. Nothing else. Finite slideshow rules from section 1. No Pause/Play button.

### 3.5 Demo account pages (`/signup/` and `/login/` only)

- Each page has a visible note above the form: **"Demo mode: type anything and press the button."** and a second line: "No real account is created. Nothing you type is sent anywhere or checked."
- Fields: Name (signup only), Email, Password. All **optional** and **unvalidated**: no required attributes, no format checks, empty is allowed. Labels, correct `autocomplete`, 44 px targets, proper `<form>` with Enter to submit.
- Submit: store only `{name: typedName || "Guest", signedInAt}` in localStorage (try/catch), never store the password or email, then go to `/tonight/` (creating the demo household if none exists). Header shows "Hi, <name>" with a "Log out" button that clears it. If storage fails, keep it in memory.
- No fake security claims, no "forgot password", no social login, no Cognito, no backend route. Add an ADR: demo accounts, why, and how real auth would work (Cognito and a JWT authorizer, already designed in PROMPT_FRONTEND.md F6b). Playwright: both pages submit empty and with garbage input and reach Tonight; axe clean in both themes.

### 3.6 Tonight page

Apply 3.1: remove boxed-everything; keep the meter (text + shape), night chart with table, why panel, actions, voice player with transcript, WhatsApp share, what-if sliders, livestock and heater. Keep all honesty labels. Header gets a link to Analytics. Remove the old Trends page (redirect `/trends/` to `/analytics/`).

### 3.7 Architecture page: the one place that explains everything

`/architecture/` must let a judge understand the project in two minutes and map it to the submission form. Sections in this order, all in plain prose with the existing diagrams:
1. **About the project:** problem, who it is for, what it does (use the submission text from the owner's form answers).
2. **How it works:** the evening flow, step by step (forecast, risk estimate with the formula and thresholds, ranked actions, Hindi voice alert, closed loop, analytics), each step naming the AWS service that does it.
3. **Tech stack and architecture:** the diagrams (overview, data model, request flow), the hexagonal layout, the contract-first approach, test and coverage numbers read from build metadata, not typed by hand.
4. **How AWS is used:** two lists exactly as the form asks. *AWS open source:* AWS SAM, AWS Lambda Powertools for Python, AWS SDK for Python (boto3), AWS CLI. *AWS services:* API Gateway HTTP API, Lambda, DynamoDB, S3, Polly, Amplify Hosting, CloudFormation, CloudWatch, AWS Budgets, IAM; and a clearly separated **Planned** list (EventBridge Scheduler, Transcribe, Bedrock, Cognito) so nothing planned is presented as built.
5. **Well-Architected:** one short paragraph per pillar with a concrete thing in this repo.
6. **Learning and growth** (short, honest).
7. **Honesty and limits:** heuristic not validated, simulated call, recomputed history is not sensor data, unreviewed Hindi and crop sources, Ollama is local-only, demo accounts are not real security.
No marketing language (3.1 applies). Both themes; diagrams must remain legible in both (export SVG with currentColor strokes or provide both variants).

### 3.9 Dynamic left sidebar (D6)

- **Desktop (1024 px and wider):** a fixed left sidebar, 240 px expanded and 64 px collapsed. A toggle button (accessible name "Collapse sidebar" / "Expand sidebar", `aria-expanded`) switches it; the state is remembered in localStorage (try/catch) and the content area resizes smoothly (150 ms, none under reduced motion).
- **Mobile and tablet (below 1024 px):** hidden by default; a menu button in the top bar opens it as a left drawer with a dim backdrop. Focus moves into the drawer, is trapped while open, Escape and the backdrop close it and focus returns to the button. Choosing a tab closes it.
- **Items (top to bottom):** Home, Tonight, Analytics, Architecture; a divider; then, if logged out, Log in and Sign up; if logged in, "Hi, <name>" and Log out; at the bottom the theme toggle. Tonight and Analytics are hidden until a household exists, replaced by a "Try the demo" item, so a first visit is never a dead end.
- **Dynamic behaviour:** the active tab is highlighted with `aria-current="page"` (a left rule plus bold text, not colour alone); in collapsed mode each item shows a small line icon plus a tooltip and keeps its accessible name; Tonight shows a small text risk tag (for example "HIGH") taken from the current assessment, and Analytics shows the number of HIGH nights this month, both only when the data is already loaded (no extra requests). Items are a `<nav aria-label="Main">` list, one tab stop per item, visible focus ring.
- **Anti-slop applies:** plain text labels, simple 1.5 px outline icons only, one accent, no glow, no hover animation beyond a background change.
- **Tests:** collapse state persists; drawer focus trap and Escape; active item; keyboard order; axe clean in both themes at 1440 px, 768 px and 320 px.

### 3.8 Verification gate (Phase 6)

1. `make check` green; new tests for analytics aggregation, route validation, demo account pages, theme toggle persistence, finite slideshow logic, no-flash theme script.
2. axe (Playwright) on `/`, `/tonight/`, `/analytics/`, `/signup/`, `/login/`, `/architecture/` in **both** themes: zero serious or critical issues.
3. `python scripts/contrast_check.py` passes both themes.
4. Lighthouse mobile (throttled): accessibility at least 95; record performance, LCP, CLS. Bundles: `/` and `/tonight/` no larger than the ADR 0006 baseline; `/analytics/` at most 120 KB gzip.
5. Anti-slop audit per 3.1 completed in writing; grep proves none of the banned phrases, no `linear-gradient` except the scrim, no emoji, no purple hues (`#7`/`#8`/`#9` violet ranges) remain.
6. 320 px and 200 % zoom; keyboard-only pass of home, demo path, analytics, signup, login; theme toggle works with keyboard.
7. Deploy: `./scripts/deploy.sh backend` (analytics route), `web`, `verify`; run smoke S0 to S21. Capture fresh screenshots (both themes) into docs/screenshots and README. Confirm no screenshot shows secrets or the account id.
8. Update RULES.md (owner decisions), ARCHITECTURE.md (analytics route), README, docs/contracts.md, DEPLOY.md only where a command changed.

---

## 4. Cut order if time runs short (never cut the first four)

Keep: themes and anti-slop home, Analytics (14 nights plus 12-month bars), demo signup/login, architecture explainer, verification gate.
Cut first: Hindi templates for analytics sentences, "this winter vs last" comparison, the longest-run sentence, extra screenshots, the 12-month table (keep the chart plus table toggle).

## 5. After the build (you, not the agent)

- Re-record or trim the video so it shows: home, demo, Tonight, **Analytics**, the architecture page, the theme toggle (light and dark).
- Update the submission text: mention Analytics, and state that sign-up and login are demo-mode only. Keep EventBridge, Transcribe, Bedrock and Cognito under "planned".
- The deployed link stays https://hoarfrost.amplify.app. Confirm `AllowedOrigin` matches it (`./scripts/deploy.sh status`).