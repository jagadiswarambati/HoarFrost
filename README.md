# Hoarfrost

**Tonight's cold, handled before dusk.**

Hoarfrost is a cold-night action agent designed for farming households in India. At 4 PM it delivers a Hindi voice alert (simulated call inside the web app) saying what to do before dark — protect sensitive crops from ground frost, protect calves from cold, and at 8 PM remind households never to sleep near a charcoal or coal heater in a closed room — then records each action as done or skipped.

Built for the **WeMakeDevs x AWS Winter Hacks** (Bharat Builds Tour), 17–20 Dec 2026.

![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Next.js 16](https://img.shields.io/badge/Next.js-16%20static%20export-000000?logo=nextdotjs&logoColor=white)
![AWS Serverless](https://img.shields.io/badge/AWS-ap--south--1%20SAM-FF9900?logo=amazonaws&logoColor=white)
![License MIT](https://img.shields.io/badge/License-MIT-green)

| Resource | Status / Link |
| --- | --- |
| Live API (`ap-south-1`) | `https://sew7frfom2.execute-api.ap-south-1.amazonaws.com/prod` |
| Architecture & diagrams | [`ARCHITECTURE.md`](ARCHITECTURE.md) (also built at `/architecture/`) |
| API contract | [`docs/openapi.json`](docs/openapi.json) · [`docs/contracts.md`](docs/contracts.md) |
| Live web app (Amplify Hosting) | Pending (H2) |
| Demo video (under 3 min) | Pending (L12) |
| Build story (AWS Builder Center) | Pending (L12) |

> [!IMPORTANT]
> **Honest scope.** Hoarfrost estimates frost risk with a **transparent rule-based heuristic**. It is **not** a validated agronomic model, has not been field-tested, and its thresholds (`reviewed: false`) are starting values pending review by a KVK or agriculture-university advisory. The evening voice alert is a **simulated call inside the web app** — not real telephony or SMS. Replay data is always labelled on screen and in the API.

---

## Table of Contents

- [The Problem](#the-problem)
- [Who It Is For](#who-it-is-for)
- [What It Does](#what-it-does)
- [Feature Status](#feature-status)
- [Positioning](#positioning)
- [How It Works](#how-it-works)
- [Risk Engine and Modules](#risk-engine-and-modules)
- [AWS Architecture](#aws-architecture)
- [Accessibility, Security, and Privacy](#accessibility-security-and-privacy)
- [API Reference](#api-reference)
- [Verification and Smoke Ladder](#verification-and-smoke-ladder)
- [Run Locally](#run-locally)
- [Deploy](#deploy)
- [Repository Layout](#repository-layout)
- [How This Was Built](#how-this-was-built)
- [Known Limits and Roadmap](#known-limits-and-roadmap)
- [Judging Criteria Map](#judging-criteria-map)
- [License](#license)

---

## The Problem

Regional cold-wave alerts say *"it will be cold"*. They do not tell an individual household that on a clear, calm night the ground surface can cool below freezing even when the 2 m forecast reads a few degrees above zero — or rank what to do before dusk for *this* crop, *these* calves, and *this* heater.

Sourced context (no invented figures):
- **Radiation frost physics:** clear skies and calm winds drive strong radiative cooling near the ground overnight ([FAO Frost Protection Manual](https://www.fao.org/4/y7223e/y7223e00.htm)).
- **Carbon monoxide hazard in winter:** an AIIMS Delhi retrospective of fatal carbon-monoxide poisoning found **90% of incidents occurred between November and February** ([PMC5848400](https://pmc.ncbi.nlm.nih.gov/articles/PMC5848400/)).
- **Livestock cold-wave protection:** overhead shelter, dry bedding, windbreaks, and lukewarm water follow cold-wave preparedness guidance ([NDMA Cold Wave](https://ndma.gov.in/Natural-Hazards/Cold-Wave)).
- No clean national frost crop-loss statistic was found, so the crop problem is stated qualitatively rather than inventing a figure.

## Who It Is For

**Ramesh** (demo persona), a potato farmer with calves and a household that uses a charcoal heater on cold nights. The demo starts from a single **"Try the demo"** click — no login and no pre-seeded data required.

## What It Does

1. **Computes** tonight's ground-frost risk over the `22:00–07:00 IST` window from hourly cloud cover, wind speed, 2 m air temperature, and dew point (Open-Meteo forecast with 12-hour cache).
2. **Explains** every alert with a shared numbers table, a plain-language reason, risk level shown as **text + icon** (not colour alone), and a `data_source` badge (`live`, `cache`, or `replay`).
3. **Speaks** a concise simulated Hindi voice alert using Amazon Polly (`Kajal`, neural `hi-IN`, cached in S3 by SHA-256 content hash), always paired with visible Hindi (`lang="hi"`) and English (`lang="en"`) transcripts.
4. **Closes the loop** with an idempotent action state machine (`pending -> done | skipped`; duplicate confirm returns `200`, reversal returns `409 invalid_transition`).
5. **Switches modes** cleanly per request between **Live now** and labelled **Replay** nights (`GET /scenarios`), with a persistent `role="status"` banner, page title update, and transcript label.
6. **Reuses one extensible module registry** (`frost`, `livestock`, `heater`) where warm nights (`cold_risk: false`) and insufficient data silence all modules automatically.
7. **Publishes its own architecture** at `/architecture/` as committed SVGs generated from [`ARCHITECTURE.md`](ARCHITECTURE.md), guarded against drift by `scripts/verify_rules.py`.

---

## Feature Status

| Layer | Feature | Status |
| --- | --- | --- |
| L0–L1 | Foundation, contracts, OpenAPI drift check, SAM stack (`ap-south-1`), error envelope | Built & deployed |
| L2 | Pure domain risk engine, IST night anchoring, Hypothesis property tests | Built & tested |
| L3 | Sourced advice catalog (`advice.json`), Devanagari speech numbers, banned-terms tests | Built & tested (`reviewed_by: null`) |
| L4 | Open-Meteo adapter (3 s timeout, retries), 12 h cache rule, replay fixture loader | Built & tested |
| L5 | Single-table DynamoDB store, `POST/GET /households`, `GET /tonight/{id}`, TTL checks | Built & deployed |
| L6 | Polly `Kajal` neural synthesis, SHA-256 S3 audio cache, presigned GET URLs, `POST /calls/{id}/run` | Built & deployed |
| L7 | Accessible Next.js 16 static web app (`/` judge path, `/tonight/`), Vitest, Playwright + axe | Built & verified locally |
| L8 | Action confirmation state machine (`200/200/409/404`), `ActionChecklist` UI | Built & deployed |
| L9 | `GET /scenarios`, per-request replay mode, persistent replay banner, transcript/title label | Built & deployed |
| L10 | Extensible module registry (`frost`, `livestock`, `heater` at 8 PM), `ModuleCard` UI | Built & deployed |
| A1 | `/architecture/` route, 6 committed SVGs, text alternatives, `E36` drift guard in `verify_rules.py` | Built & verified locally |
| F3–F7 | History (`/trends/` → redirected to `/analytics/`), Advisor (rules + local Ollama), Crop suggestions, Saved farms, PWA offline stale banner | Built & deployed (backend) |
| Polish (D1–D6) | Dual themes (`night field` dark & `paper` light), dynamic left sidebar/drawer, anti-slop home with finite slideshow, Analytics (`GET /households/{id}/analytics` 14d + 12m Open-Meteo Archive), demo-only `/signup/` & `/login/`, 7-section `/architecture/` explainer | Built, backend deployed (`S0`–`S21` live), Playwright `10/10` dual-theme axe clean |
| H2 | Amplify Hosting deployment + custom `AllowedOrigin` | Blocked by account Amplify app quota (`LimitExceededException`; `campuspilot` untouched) |
| H3 | Real historical Open-Meteo archive replay fixture (`scripts/fetch_replay.py`) | Optional / pending (`replay_sample_cold.json` is labelled synthetic) |
| H4 | Native Hindi speaker review of `backend/config/advice.json` | Pending (`reviewed_by: null`) |
| W1–W6 | Calibration, groups overview, text/voice questions (Transcribe), Scheduler/DLQ, Bedrock phrasing | Roadmap (not built) |
| L11–L12 | Full Well-Architected audit, preflight script, demo video, submission | Pending |

---

## Positioning

- **IMD** already issues regional ground-frost and cold-wave warnings. Hoarfrost complements them with household-specific, explained, voice-first, closed-loop delivery and is **not benchmarked** against IMD.
- The 4 PM and 8 PM alerts are **simulated calls inside the web app**, not real telephony or SMS.
- Risk comes from a transparent rule-based heuristic over weather forecasts, not a trained ML model.

---

## How It Works

Every diagram below reflects **only what is built today**. Full diagrams (hexagonal layers, judge path, DynamoDB single table, risk engine & module registry, security & graceful degradation) live in [`ARCHITECTURE.md`](ARCHITECTURE.md) and inside the app at `/architecture/`.

```mermaid
flowchart LR
    farmer(["Household<br/>phone browser"])
    subgraph aws["AWS account (ap-south-1)"]
        api["API Gateway<br/>HTTP API"]
        lambda["Lambda (Python 3.12, x86_64)<br/>ApiFunction"]
        ddb[("DynamoDB<br/>single table")]
        s3[("S3 private bucket<br/>audio cache")]
        polly["Polly<br/>Kajal hi-IN neural"]
        cw["CloudWatch<br/>logs, metrics, X-Ray"]
        budget["AWS Budgets<br/>USD 5 alert at 80%"]
    end
    web["Next.js static export<br/>(Amplify H2 pending)"]
    meteo["Open-Meteo<br/>forecast API"]
    farmer -->|HTTPS| web
    web -->|fetch JSON| api
    api --> lambda
    lambda --> ddb
    lambda --> s3
    lambda --> polly
    lambda -->|3 s timeout, 12 h cache| meteo
    lambda --> cw
    farmer -->|presigned GET audio| s3
    budget -.->|actual spend alert| cw
```

---

## Risk Engine and Modules

All logic in `backend/src/hoarfrost/domain/` is pure Python (no `boto3`, no HTTP clients, no implicit clock — enforced by `scripts/verify_rules.py`).

### Formula (`domain/risk.py`, unrounded comparisons in °C)

```text
delta_rad = A * (1 - cloud_cover_pct / 100) * max(0, 1 - wind_ms / B)
t_ground  = temp_2m_c - delta_rad - site_adjust_c
```

| Parameter (`backend/config/thresholds.json`) | Starting value | Status |
| --- | --- | --- |
| `crop_thresholds_c` (`sensitive` / `moderate` / `hardy`) | `1.0 °C` / `0.0 °C` / `-2.0 °C` | `reviewed: false` |
| `rad_coeff_a_c` (`A`) / `wind_scale_b_ms` (`B`) | `3.0 °C` / `4.0 m/s` | `reviewed: false` |
| `watch_margin_c` | `1.5 °C` | `reviewed: false` |
| `uncertainty_band_c` | `1.0 °C` (triggers 10 PM re-check line) | `reviewed: false` |
| `warm_night_offset_c` | `6.0 °C` (`min t_2m > T + 6` silences all modules) | `reviewed: false` |
| `min_usable_hours` | `6` of `9` hours in `22:00–07:00 IST` (else `INSUFFICIENT_DATA`) | `reviewed: false` |
| `low_lying_adjust_c` | `1.0 °C` (capped at `2.0 °C`) | `reviewed: false` |
| `calf_trigger_c` | `7.0 °C` (night minimum `t_2m`) | `reviewed: false` |
| `heater_trigger_c` | `10.0 °C` (night minimum `t_2m`, `kind="8pm"` only) | `reviewed: false` |

### Extensible Module Registry (`domain/modules.py`)

| Module | Activation rule | Actions (`backend/config/advice.json`, `v1.1.0`) |
| --- | --- | --- |
| `frost` | Crops present, `cold_risk` true, sufficient data | `HIGH`: light irrigation, cover seedlings; `WATCH`: keep covers ready |
| `livestock` | `calf` in `animals`, `cold_risk` true, `min t_2m <= 7.0 °C` | Bring calves inside, dry bedding & windbreak, warm drinking water |
| `heater` | `kind="8pm"`, `charcoal`/`coal`/`wood`, `cold_risk` true, `min t_2m <= 10.0 °C` | Never sleep with solid-fuel heater in closed room; keep window slightly open |

Hindi advice copy (`text_hi`) is flagged `reviewed_by: null` until reviewed by a fluent Hindi speaker. Every action is tested against `backend/config/banned_terms.json` (no doses, pesticides, medicines, smoke, or bonfire advice).

---

## AWS Architecture

Defined as code in [`template.yaml`](template.yaml) (AWS SAM, region `ap-south-1`, architecture `x86_64` per [`docs/adr/0004-lambda-architecture.md`](docs/adr/0004-lambda-architecture.md)):

| Service | Role in built system |
| --- | --- |
| **Amazon API Gateway (HTTP API)** | Public JSON endpoints, explicit CORS (`AllowedOrigin`), throttling `10 req/s` / burst `20` |
| **AWS Lambda (`ApiFunction`)** | Single Python 3.12 (`x86_64`, 512 MB, 15 s, X-Ray Active) codebase using Lambda Powertools |
| **Amazon DynamoDB** | Single on-demand table (`PK`, `SK`), SSE enabled, TTL attribute `ttl` (also checked on every read) |
| **Amazon S3** | Private bucket, Block Public Access on, SSE-S3, non-TLS deny policy, 1d/7d lifecycle, presigned GET |
| **Amazon Polly** | Hindi neural voice `Kajal` (`hi-IN`, `TextType="text"`), cached in S3 under `audio/{sha256}.mp3` |
| **Amazon CloudWatch & X-Ray** | Structured JSON logs (14-day retention, hashed `hh_ref`), Powertools metrics, active traces |
| **AWS Budgets** | Monthly USD 5 cost alert at 80% actual spend (alert only, not a hard spending cap) |

**Region note (`ap-south-1`, [`docs/adr/0001-region.md`](docs/adr/0001-region.md)):** Polly `Kajal` (`hi-IN`, neural) is verified available. Amazon Transcribe returned `SubscriptionRequiredException` (W4 deferred) and Bedrock invocation is unverified (W6 deferred).

---

## Accessibility, Security, and Privacy

### Accessibility (targets WCAG 2.2 AA)
- Visible Hindi (`lang="hi"`) and English (`lang="en"`) transcripts alongside the `<audio controls>` player (no autoplay).
- Risk shown as **text + geometric icon**, never colour alone; non-frost modules display `"Action needed"` instead of `"High frost risk"`.
- Keyboard-operable controls, skip link, `:focus-visible`, 44×44 px touch targets, `aria-live="polite"` status updates, `prefers-reduced-motion`, self-hosted `Noto Sans Devanagari`.
- Scrollable keyboard-focusable diagram regions (`tabIndex={0}`) and `<details>` `"Text version"` disclosures with image-error fallback on `/architecture/`.
- Automated `@axe-core/playwright` checks verify **zero serious or critical violations** on `/`, `/tonight/` (Live & Replay 8 PM), and `/architecture/`, plus zero page-level horizontal scroll at `320px`.

### Security & Privacy
- **Least-privilege IAM** (`scripts/verify_rules.py` rejects `Action: "*"` on Allow statements and requires justifying comments on every `Resource: "*"`).
- **Input validation:** strict Pydantic v2 models (`extra="forbid"`), 256 KB body cap, India bounding box (`lat 6–38`, `lon 68–98`), control-char/HTML/emoji rejection on `first_name`.
- **Data minimisation:** stores first name, language, coordinates rounded to 2 decimals, crops, animals, and heater type — **no phone numbers, no exact addresses, no raw recordings**.
- **Object keys only:** DynamoDB stores S3 `audio_key`, never presigned URLs; URLs are signed for 15 minutes on read.
- **No login (documented residual risk):** household IDs are random UUID4 capability tokens expiring after 14 days with per-household daily caps (`50` calls, `30` questions).
- **Security headers:** Report-Only CSP and headers documented in [`docs/adr/0005-csp-and-headers.md`](docs/adr/0005-csp-and-headers.md) and [`amplify.yml`](amplify.yml).

---

## API Reference

### Built & Deployed Routes (synced with [`docs/openapi.json`](docs/openapi.json))

| Method & Path | Purpose |
| --- | --- |
| `GET /health` | Liveness, version (`0.1.0`), and AWS region |
| `GET /scenarios` | List replay weather fixtures (`id`, `label`, `place`, `night_date`, `source_url`) |
| `POST /households` | Create a data-minimised household profile (`201 {household_id}`) |
| `GET /households/{id}` | Read household profile (`400` malformed ID, `404` unknown/expired) |
| `GET /tonight/{id}?scenario=&kind=` | Explained frost assessment, `data_source`, `modules[]`, actions (`kind`: `4pm`\|`8pm`) |
| `POST /calls/{id}/run` | Generate idempotent simulated call (`4pm`\|`8pm`, optional `scenario`) + cached Polly MP3 |
| `POST /actions/{id}/{action_id}/confirm` | Confirm action `done` or `skipped` (`200` no-op repeat, `409 invalid_transition`, `404` cross-household) |

Every non-2xx response uses:
```json
{"error": {"code": "string", "message": "string", "request_id": "string"}}
```

### Planned Roadmap Routes (not built)
- `W2`: `GET /groups/{group}/overview`, `POST /groups/{group}/refresh`
- `W3`: `POST /questions/{id}`
- `W4`: `POST /voice/{id}/uploads`, `POST /voice/{id}/questions`, `GET /voice/jobs/{job_id}`

---

## Verification and Smoke Ladder

Latest verified outputs (commits through `d1b81f9`):
- **`make check`:** `ruff check` & `format --check` clean (61 files) · `mypy` clean (32 files) · `pytest` **`145 passed, 1 deselected`** (**`90.20%`** total coverage) · `eslint` clean · `tsc --noEmit` clean · `prettier --check` clean · `vitest` **`14 passed` (5 files)** · OpenAPI drift check **`[PASS]`** · `verify_rules.py` **`8/8 [PASS]`** (including `A-4/E36` architecture drift).
- **Playwright + axe:** **`2 passed`** (`/`, `/tonight/` live & replay 8 PM, `/architecture/`, zero serious/critical violations, `320px` safe).
- **Initial JS gzip budget (measured on `web/out/`):** `/` `176.6 KB`, `/tonight/` `180.4 KB`, `/architecture/` `175.7 KB` (Next.js 16 + React 19 baseline documented in [`docs/adr/0006-web-bundle-size.md`](docs/adr/0006-web-bundle-size.md); zero Mermaid bundled).

Live smoke ladder (`scripts/smoke.py --api <ApiUrl>`):

| Step | Check | Latest live result |
| --- | --- | --- |
| `S0` | Smoke ladder initialized | PASS |
| `S1` | `GET /health` returns 200, version, region, request ID | PASS (`ap-south-1`) |
| `S1b` | Unknown route `404` & wrong method `405` return error model | PASS |
| `S2` | `POST /households` valid `201` + 7 invalid payloads `400` | PASS |
| `S3` | `GET /households/{id}` returns `200`, `404`, `400` | PASS |
| `S4` | `GET /tonight/{id}` returns `live`/`cache` with explained numbers | PASS (`cache`, `LOW`) |
| `S5` | `POST /calls/{id}/run` Devanagari, idempotent, playable audio URL | PASS (`audio_status=ready`) |
| `S7` | Action confirm `200` / repeat `200` / reversal `409` / `404` / `404` | PASS (`summary=1/5 done`) |
| `S8` | `GET /scenarios`, replay `HIGH`, unknown `404`, live unaffected | PASS (`replay=sample_cold/HIGH`) |
| `S9` | Modules: Ramesh 8 PM (`frost`/`livestock`/`heater`), wheat-only (`frost`), warm (`0`) | PASS |
| `S15` | `/architecture` SVGs & `index.json` hash match `ARCHITECTURE.md` | PASS (offline check) |

---

## Run Locally

```bash
git clone <repo-url> hoarfrost && cd hoarfrost
make install          # installs backend[dev] into backend/.venv and web dependencies
make check            # ruff, mypy, pytest, eslint, tsc, prettier, vitest, OpenAPI drift, verify_rules
make smoke            # offline smoke checks (S0, S15)
```

To run the web app against the API:

```bash
cd web
NEXT_PUBLIC_API_BASE=https://sew7frfom2.execute-api.ap-south-1.amazonaws.com/prod npm run dev
```

*(Note: `AllowedOrigin` on the live stack is currently `http://localhost:3000`.)*

## Deploy

Backend (AWS SAM):

```bash
sam validate --lint --region ap-south-1
sam build --region ap-south-1
sam deploy --stack-name hoarfrost --region ap-south-1 --capabilities CAPABILITY_IAM \
  --parameter-overrides BudgetEmail=<your-email> AllowedOrigin=<web-origin> StageName=prod BudgetLimitUsd=5
python scripts/smoke.py --api <ApiUrl-from-stack-output>
```

Web (static export in `web/out/`):

```bash
cd web
NEXT_PUBLIC_API_BASE=<ApiUrl> npm run build
```

Deploy `web/out/` to Amplify Hosting (monorepo `amplify.yml` included; H2 pending), then update `AllowedOrigin` on the stack to the Amplify URL.

---

## Repository Layout

```text
README.md  PROMPT.md  RULES.md  ARCHITECTURE.md   Overview, layered prompts, rules, diagrams
template.yaml                                     AWS SAM infrastructure
amplify.yml                                       Amplify Hosting build & headers config
.github/workflows/ci.yml                          GitHub Actions CI
backend/
  src/hoarfrost/
    domain/        Pure logic: models, timeutil, config, risk, modules, advice, actions, households
    ports/         Protocol interfaces (weather, store, speech, clock)
    adapters/      Open-Meteo, replay, caching, DynamoDB, memory fakes, Polly, S3 audio cache
    handlers/      Thin Lambda handler (api.py)
    i18n/          Hindi and English templates
  config/          thresholds.json, advice.json, banned_terms.json
  build_lambda.py  Cross-platform Linux x86_64 cp312 Lambda builder (bundles config/ & replay fixtures)
  tests/           Unit, Hypothesis property, moto, contract, and fixture tests
web/
  src/app/         Next.js static export routes (/, /tonight/, /architecture/)
  src/components/  RiskBadge, ProfileCard, TonightPanel, ModuleCard, CallPlayer, ActionChecklist, ReplayBanner, ArchitectureViewer
  public/architecture/  Committed SVGs and index.json (SHA-256 drift checked)
  e2e/             Playwright + @axe-core/playwright tests
scripts/           verify_rules.py, smoke.py, export_openapi.py, check_openapi_drift.py,
                   fetch_replay.py, pick_demo_location.py, render_diagrams.sh, generate_arch_assets.py
docs/              contracts.md, openapi.json, requirements.md, edge-cases.md, HANDOFF.md, runbook.md, adr/
```

---

## How This Was Built

Hoarfrost was built one layer at a time (`L0`–`L10` + `A1`) following [`PROMPT.md`](PROMPT.md) and [`RULES.md`](RULES.md), with one Conventional Commit per layer, `docs/HANDOFF.md` updated at every boundary, and automated checks running continuously.

**AI assistance disclosure (`RULES.md` P-10):** AI coding assistance (Antigravity) was used to draft code, tests, infrastructure templates, and documentation under human review and approval for architecture decisions, AWS credentials, deployments, and scope boundaries.

## Known Limits and Roadmap

**Known limits:**
- Heuristic frost model — not field-validated; thresholds marked `reviewed: false`.
- Hindi advice copy (`advice.json` `v1.1.0`) pending native-speaker review (`reviewed_by: null`).
- Bundled `replay_sample_cold.json` fixture is explicitly labelled synthetic test data until replaced/supplemented via `scripts/fetch_replay.py`.
- Simulated web-app call only; real telephony (e.g. Amazon Connect IVR) is roadmap.
- No login — UUID4 capability URLs with 14-day TTL and daily caps.
- Initial JS bundle on `/` is `176.6 KB gzip` vs `Q-10`'s `150 KB` target (`docs/adr/0006-web-bundle-size.md`).
- Amplify Hosting app (H2) is not yet provisioned; `AllowedOrigin` is `http://localhost:3000`.

**Roadmap:** Amplify Hosting deploy (H2), real historical cold-night replay fixture (H3), Hindi copy review (H4), calibration/backtest (W1), extension-officer group view (W2), text/voice Q&A via Transcribe (W3–W4), EventBridge Scheduler + SQS DLQ (W5), verified Bedrock phrasing (W6), Well-Architected audit & preflight (L11–L12).

## Judging Criteria Map

| Criterion | Where to look |
| --- | --- |
| Idea and impact | [The Problem](#the-problem), closed-loop action checklist, multi-module design |
| Built on AWS | [AWS Architecture](#aws-architecture), [`template.yaml`](template.yaml), [`ARCHITECTURE.md`](ARCHITECTURE.md), `/architecture/` |
| Design and usability | [Accessibility](#accessibility-security-and-privacy), Playwright + axe (`0` serious/critical) |
| Execution | [Verification and Smoke Ladder](#verification-and-smoke-ladder) (`S0`–`S9` live, `90.20%` coverage), layered git commits |
| Demo video | Pending (L12) |

## License

MIT — see [`LICENSE`](LICENSE).
