# Hoarfrost

**A cold-night frost action agent for farming households in India.**
It reads tonight's forecast, estimates ground temperature with an open rule-based model, and tells the household what to do before dusk: a Hindi voice alert, a ranked action checklist, and a record of what was actually done.

**Live demo:** https://hoarfrost.amplify.app (no login needed: press *Try the demo*)
**Demo video:** `<YouTube link>`
**Built for:** WeMakeDevs x AWS Winter Hacks (Bharat Builds Tour), December 2026. Solo project.

<!-- Add screenshots: docs/screenshots/home-dark.png, tonight-high.png, analytics-light.png -->
| Home | Tonight (HIGH risk) | Analytics |
| --- | --- | --- |
| ![Home](docs/screenshots/home-dark.png) | ![Tonight](docs/screenshots/tonight-high.png) | ![Analytics](docs/screenshots/analytics-light.png) |

---

## 1. The problem

On a clear, calm winter night the ground radiates heat to the sky and can fall several degrees below the air temperature reported in a forecast. A smallholder can lose a crop, and a calf or a charcoal heater adds further risks, with no warning in their own language and no clear instruction on what to do.

Generic weather apps give an air temperature. They do not say *whether your crop is at risk tonight*, *why*, or *what to do first*.

## 2. What Hoarfrost does

1. **Estimates tonight's frost risk** for the household's location and crop (LOW, WATCH or HIGH) over the 22:00 to 07:00 IST window.
2. **Explains why**, showing every input (minimum air temperature, cloud cover, wind), the formula and the crop threshold.
3. **Speaks the warning in Hindi** with a transcript (Amazon Polly). In this app the call is simulated and labelled as such.
4. **Gives a ranked checklist** for the crop, the calf and the heater. The farmer marks each action *Done* or *Skip*, which closes the loop on what was actually done.
5. **Analyses past nights and the year**: the last 14 nights and a 12-month view of frost-risk nights, recomputed with the same rules and labelled as model data, not sensor readings.
6. **Suggests crops** from a curated, sourced list, with unreviewed items clearly labelled.
7. **Offers an optional advisor.** A model may phrase advice but never decide it: the backend verifies every answer against the allowed actions and numbers, and falls back to the rules text if verification fails. It runs on built-in rules for everyone, or on the user's own local Ollama after an explicit click.

### The risk model

```
radiative_cooling = A x (1 - cloud / 100) x max(0, 1 - wind / B)      A = 3.0 C, B = 4.0 m/s
ground_temp       = air_temp - radiative_cooling - site_adjustment
HIGH   if ground_temp <= crop threshold
WATCH  if ground_temp <= crop threshold + 1.5 C
```

Crop thresholds: sensitive 1.0 C, moderate 0.0 C, hardy -2.0 C. Calf trigger 7 C, heater advice from 10 C. With fewer than 6 usable hours of data the result is `INSUFFICIENT_DATA`, never a guess.

> **This is a transparent heuristic, not a validated agronomic model.** Radiative cooling on clear, calm nights is the established physical idea (see the FAO frost-protection guidance); the coefficients here are simple, documented and unit-tested, and are not calibrated against local sensors.

## 3. Architecture

```mermaid
flowchart LR
    U["Farmer / browser"] --> AMP["AWS Amplify Hosting<br/>Next.js static site"]
    AMP --> APIGW["Amazon API Gateway<br/>HTTP API (prod)"]
    APIGW --> L["AWS Lambda<br/>Python 3.12, Powertools"]
    L --> DDB[("Amazon DynamoDB<br/>single table, TTL")]
    L --> S3[("Amazon S3<br/>private audio bucket")]
    L --> POLLY["Amazon Polly<br/>hi-IN neural voice"]
    L --> OM["Open-Meteo<br/>forecast and history"]
    L --> CW["Amazon CloudWatch<br/>logs, metrics, alarms"]
    U -. "optional, after a click" .-> OLL["Ollama on the user's laptop"]
    OLL -. "output verified by" .-> L
```

Full diagrams, the data model, the request flow and design decisions are in [`ARCHITECTURE.md`](ARCHITECTURE.md) and on the in-app `/architecture/` page.

**Design principles**
- **Hexagonal (ports and adapters).** The risk engine is pure Python with no cloud imports; DynamoDB, S3, Polly and the weather source sit behind adapters, so everything is testable offline.
- **Contract first.** `docs/contracts.md` and the OpenAPI document define every route; TypeScript types are generated from it.
- **Honest by design.** Heuristic notice, "simulated call" label, replay badge, "recomputed, not sensor data". No invented numbers.
- **Untrusted model output.** An LLM never reaches the user unverified.
- **Infrastructure as code, terminal only.** No console clicking is needed to deploy.

## 4. AWS usage

**AWS open source:** AWS SAM, AWS Lambda Powertools for Python, AWS SDK for Python (boto3), AWS CLI.

| Service | Role in Hoarfrost |
| --- | --- |
| Amazon API Gateway (HTTP API) | Public REST API, CORS, `prod` stage |
| AWS Lambda (Python 3.12) | Risk engine, actions, history, analytics, advisor verifier |
| Amazon DynamoDB | One on-demand table; households, assessments, action loop, forecast cache; TTL expiry |
| Amazon S3 | Private bucket for generated voice audio; short-lived presigned URLs |
| Amazon Polly | Hindi neural voice (Kajal, hi-IN) for the alert |
| AWS Amplify Hosting | Static Next.js site, deployed from the terminal by zip upload; security headers via CLI |
| AWS CloudFormation | Stack generated by SAM |
| Amazon CloudWatch | Structured logs, metrics, alarms |
| AWS Budgets | USD 5 budget with an 80% alert |
| AWS IAM | Least-privilege role per function; no wildcard access |

**Planned (not built):** Amazon EventBridge Scheduler (17:30 IST evening alert), Amazon Transcribe (Hindi voice questions), Amazon Bedrock (cloud advisor), Amazon Cognito (real accounts).

**Well-Architected pillars**

| Pillar | Evidence in this repo |
| --- | --- |
| Operational excellence | SAM template, scripted deploys, smoke-test ladder, structured logs |
| Security | Least-privilege IAM, private S3, no secrets in git, security headers, input validation |
| Reliability | Designed failure states, forecast cache, deterministic replay mode, TTL data expiry |
| Performance efficiency | Static site, optimised images, small bundles, edge-served hosting |
| Cost optimisation | Serverless pay-per-use, on-demand DynamoDB, budget alert |
| Sustainability | No always-on servers; compute only when a request arrives |

## 5. Features at a glance

| Area | What you get |
| --- | --- |
| Tonight | Risk meter (text, shape and colour), hourly night chart with table view, "why" panel, what-if sliders (cloud and wind), actions with progress, voice player with transcript, WhatsApp share |
| Analytics | Last 14 nights, 12-month frost-risk bars, coldest night, plain-language summary generated from the numbers |
| Crop suggestions | Educational classes with a source or an "unreviewed" label |
| Advisor | Built-in rules, or local Ollama after a click; every answer shows *Verified* or *Fallback* |
| Interface | Light and dark themes, collapsible sidebar, keyboard operable, mobile friendly |
| Accounts | Demo-mode sign-up and log-in only: accept any input, nothing stored on a server |

## 6. API

Base URL: `https://sew7frfom2.execute-api.ap-south-1.amazonaws.com/prod`

| Method and route | Purpose |
| --- | --- |
| `GET /health` | Liveness |
| `POST /households` | Create a household (expires automatically) |
| `GET /households/{id}` | Read a household |
| `GET /tonight/{id}` | Tonight's assessment, reasons, ranked actions |
| `POST /actions/{id}/{action_id}/confirm` | Record an action as done or skipped |
| `GET /households/{id}/history?days=14` | Past nights |
| `GET /households/{id}/analytics?months=12` | 14 nights plus 12-month aggregates |
| `GET /households/{id}/suggestions` | Crop suggestions |
| `POST /advisor/context`, `POST /advisor/verify` | Grounded prompt and output verification |

Errors share one model with a request id. Exact schemas: [`docs/contracts.md`](docs/contracts.md).

## 7. Run it locally

Requirements: Python 3.12, Node 20+, AWS SAM CLI, AWS CLI (only needed to deploy).

```bash
git clone <repo-url> hoarfrost && cd hoarfrost

# backend: lint, types, tests with coverage
make check

# frontend
cd web && npm ci && npm run dev        # http://localhost:3000
```

The app also runs in **replay mode** (recorded forecasts, no network) so the demo path is deterministic.

## 8. Deploy

Everything is deployed from the terminal with a named AWS CLI profile; no access keys are stored in the repo. See [`DEPLOY.md`](DEPLOY.md) for the full, click-free procedure.

```bash
./scripts/deploy.sh check      # tools, profile, region
./scripts/deploy.sh backend    # sam build + sam deploy
./scripts/deploy.sh web        # static export, zip, Amplify deployment, headers
./scripts/deploy.sh verify     # smoke tests against the live API
./scripts/deploy.sh status     # outputs and URLs
```

## 9. Testing and quality

- Unit tests for the risk engine, aggregation, verifier and adapters; API contract tests; frontend component tests (Vitest); end-to-end tests with accessibility scans (Playwright and axe) in both themes.
- Backend: 105+ tests, about 94% coverage at the last full check (`make check`).
- Contrast ratios are computed by script for both themes; text meets WCAG 2.2 AA.
- A smoke-test ladder runs against the deployed API after each backend deploy.
- Secrets never enter git; `.deploy.env` and handoff notes are ignored.

## 10. Security and privacy

- No real personal data is required. Households are created with a first name, place and crop, and expire automatically (DynamoDB TTL).
- Household ids act as capability tokens; the API validates all input and rate-limits per household.
- Audio is stored in a private bucket and served through short-lived presigned URLs.
- Least-privilege IAM per function; CORS limited to the site origin; security headers on the site.
- Model output (including a local model) is untrusted and verified before display. The app never contacts `localhost` unless the user clicks *Use my local AI*.
- Demo-mode sign-up and log-in are **not real authentication**; they store only a display name in the browser.

## 11. Honest limits

- The risk model is a heuristic and has not been validated against field sensors or local agronomy.
- The Hindi voice call is simulated; there is no telephony or SMS yet.
- Past nights and the 12-month view are recomputed from model weather data, not measurements, and say nothing about crop losses or savings.
- Hindi strings and some crop sources are marked *unreviewed* until checked by a fluent speaker and a local agriculture expert.
- The local-Ollama advisor works only on the user's own machine and needs a one-time browser and Ollama setup.
- Forecasts depend on the external Open-Meteo service.

## 12. Roadmap

1. Scheduled evening alerts with Amazon EventBridge Scheduler.
2. Real outbound voice and SMS delivery.
3. Hindi voice questions with Amazon Transcribe.
4. Cloud advisor on Amazon Bedrock using the same verifier.
5. Real accounts with Amazon Cognito and a JWT authorizer.
6. Validation against local sensors and extension-worker feedback; more regional languages.

## 13. Repository map

```
backend/           Lambda code: domain (pure), adapters, handlers, config JSON
web/               Next.js static site, components, tests, e2e
docs/              contracts, ADRs, threat model, accessibility notes, screenshots
scripts/           deploy.sh, smoke tests, contrast and rules checks
template.yaml      AWS SAM template
ARCHITECTURE.md    diagrams and design decisions
DEPLOY.md          terminal deployment guide
RULES.md           engineering rules and how each is verified
PROMPT*.md         the layered build prompts used to build the project
```

## 14. Acknowledgements and credits

- Weather data: [Open-Meteo](https://open-meteo.com/).
- Photographs: credited per image in `web/public/bg/CREDITS.md` (illustrative only; the people pictured do not use or endorse Hoarfrost).
- Frost background: FAO guidance on frost protection.

## 15. License and author

`<License, for example MIT>`. Built solo by Ambati Jagadiswar Reddy for the WeMakeDevs x AWS Winter Hacks.