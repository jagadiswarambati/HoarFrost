# PROMPT.md — Hoarfrost layered build prompts (v3)

Build Hoarfrost brick by brick. Each layer adds **one feature of one part**, is verifiable on its own, ends with a commit, and leaves the system deployable.
Paste the **Master prompt** once, then **one layer prompt at a time** into your AI coding agent (Claude Code, Kiro, Antigravity or similar). Never skip ahead.

Companions: `RULES.md` (binding rules, wins on any conflict), `ARCHITECTURE.md` (diagrams and decisions; also shown in the app at `/architecture`) and `README.md` (judge-facing page, finalised in L12). Together these are the **four root documents**.

---

## 0. Flow-integrity system (why no step can be missed)

Six mechanisms keep the build coherent even if the agent's context resets:

| # | Mechanism | What it guarantees |
| --- | --- | --- |
| 1 | **Contracts first** (L0): `docs/contracts.md`, API spec generated from code (`docs/openapi.json`), TypeScript types generated from it, CI fails on drift | Backend, frontend and docs never disagree about shapes |
| 2 | **Smoke ladder** (`scripts/smoke.py`): every layer adds one step; the *whole* ladder must pass at the end of every layer | A later layer can never silently break an earlier one |
| 3 | **Handoff note** (`docs/HANDOFF.md`): each layer appends what exists, interfaces exposed, decisions, open issues | A fresh agent session resumes exactly where the last one stopped |
| 4 | **Traceability** (`docs/requirements.md`): requirement IDs R1–R19 map to layers, tests and docs | Nothing promised in the README lacks code and a test |
| 5 | **Edge-case register** (section 6, IDs E1–E38): every layer lists the E-IDs it must handle, with tests | Edge cases are handled where they belong, not rediscovered at 2 AM |
| 6 | **Human gates** (section 2, H0–H7): the steps only a person can do, placed before the layer that needs them | The agent never blocks on, or fakes, a manual step |

**Layer boundary protocol (every layer):** (a) run preconditions, (b) do the layer only, (c) run `make check` and `python scripts/smoke.py`, (d) append to `docs/HANDOFF.md`, (e) commit, (f) print `LAYER Lx DONE` with the Definition of Done from `RULES.md` §9.

**If the session resets:** paste the **Resume prompt** (section 7).

---

## 1. Master prompt (paste once per session)

````text
You are the lead engineer building "Hoarfrost", a cold-night action agent for farming households in
India, for the WeMakeDevs x AWS Winter Hacks. Hard deadline: Sunday 20 Dec 2026, 23:59 IST. A solo
human is the product owner and reviewer.

ROLES: At the start of every layer prompt you are given an AWS role (Solutions Architect, Security Engineer,
SRE, Serverless Developer, AI Services Engineer and so on). Adopt it, apply that role's AWS Well-Architected
lens first, and still obey RULES.md.

READ FIRST, IN FULL: RULES.md, then ARCHITECTURE.md, then PROMPT.md sections 0, 5 and 6, then docs/HANDOFF.md if it exists.
RULES.md is binding; if a prompt conflicts with it, follow RULES.md and tell me.

PRODUCT: At 4 PM Hoarfrost gives a household a Hindi voice alert (simulated call in the web app)
saying what to do before dark: protect the crop from ground frost, protect calves from cold, avoid
sleeping near a charcoal heater in a closed room. Risk comes from a transparent rule-based heuristic
over the weather forecast. The numbers are shown on screen, questions can be asked, and each action
is recorded as done or skipped.

WORKING AGREEMENT
1. One layer at a time, in order. Never build a future layer or "prepare" for one.
2. Run the layer's Preconditions first. If one fails, stop and tell me which and why.
3. Domain code is test-first. Handle every E-ID listed for the layer, each with a test.
4. Domain stays pure (RULES.md section 3).
5. Never invent AWS API parameters, IAM actions, quotas, prices or browser behaviour. If unsure, say
   so and check the official documentation or ask me.
6. End every layer with: make check, python scripts/smoke.py, an appended docs/HANDOFF.md entry, and one
   Conventional Commit. Show real command output. No output, no claim of success.
7. Ambiguity: choose the simplest option that satisfies RULES.md and record a short ADR.
8. All user-facing text and docs must be honest: heuristic, replay labelled, simulated call labelled,
   no unsourced numbers.
9. Finish with "LAYER Lx DONE" and the Definition of Done checklist, each item pass or fail.

Reply "READY" and wait for Layer 0.
````

---

## 2. Human gates (only a person can do these)

| Gate | When | What you do | Evidence |
| --- | --- | --- | --- |
| **H0** | Before L0 | Install git, Python 3.12, Node 20+, AWS CLI v2, SAM CLI, **Docker** (needed for arm64 builds). Create the GitHub repo. New AWS account with credits; create an IAM admin user (do not work as root); set a billing alert. Verify as a student on AWS Builder Center; add a profile photo and bio. Read the event Rules page for AI-tool and originality policy | `aws sts get-caller-identity` works; "verified" on your profile |
| **H1** | Before L1 | Pick the region. In the console confirm **Polly voice Kajal (hi-IN, neural)**, **Transcribe hi-IN** and a **Bedrock model you can enable** in it; request Bedrock model access now. Write the choice in `docs/adr/0001-region.md` | Console screenshots or notes in the ADR |
| **H2** | After L7's first push | Connect the repo to **Amplify Hosting** (monorepo, `appRoot: web`); set `NEXT_PUBLIC_API_BASE`. This variable is read **at build time**, so changing it needs a rebuild | Public URL loads |
| **H3** | During L4 | Run `scripts/fetch_replay.py` for a genuinely cold night in a cold region; also choose the **default demo location** (a cold-belt location whose real forecast tonight shows low temperatures) | Fixture file with metadata committed |
| **H4** | Before L12 and the video | A fluent Hindi speaker reviews `advice.json` and the sample call; set `reviewed_by` | Name in `advice.json` |
| **H5** | Before L12 | Get one real-person reaction (a farmer, relative, or agriculture student or officer) in a short clip or quote, with permission; collect sourced statistics (RULES.md has starting sources) | Clip or quote file; links in README |
| **H6** | After L12 | Record and edit the video (under 3:00, English subtitles) | Video link |
| **H7** | By 22:00 | Fill the form and submit; save the confirmation | Screenshot |

---

## 3. Layer map and the real clock

Dependency flow (arrows mean "needs"):

```
L0 contracts ─► L1 skeleton ─► L2 engine ─► L3 advice ─┐
                     │             │                    ├─► L5 API ─► L6 voice out ─► L7 web ─► L8 loop ─► L9 modes ─► L10 modules ─► A1 architecture page
                     └──────────► L4 weather ───────────┘
Wow layers (any subset, after L10):  W1 calibration · W2 group view · W3 text questions · W4 voice questions · W5 scheduler · W6 Bedrock
Then:  L11 hardening audit ─► L12 release pack ─► video ─► submit
```

### Time budget (honest)

Now is about Sun 03:50 IST. The deadline is 23:59; target submission is 22:00.

| Block | Hours |
| --- | --- |
| Core build L0–L10 plus A1, AI-assisted | about 6.0 |
| Hardening audit and release pack L11–L12 | about 2.0 |
| Video, writeup, submit | about 4.5 |
| Sleep (minimum) | 4.0 |
| Buffers and meals | about 2.0 |
| **Left for wow layers** | **about 0.5 to 1.0** |

So **you cannot build every wow layer.** Pick by value per hour (section 4) and stop at the gate.

| Clock (IST) | Work |
| --- | --- |
| 03:50–05:00 | H0, H1, L0, L1 (deployed skeleton early removes the biggest unknown) |
| 05:00–09:00 | **Sleep** |
| 09:00–09:45 | L2 engine |
| 09:45–10:15 | L3 advice and Hindi copy |
| 10:15–10:45 | L4 weather and replay (H3) |
| 10:45–11:30 | L5 API |
| 11:30–12:15 | L6 voice out |
| 12:15–13:30 | L7 web (H2) |
| 13:30–14:00 | L8 closed loop |
| 14:00–14:30 | L9 live and replay modes |
| 14:30–15:00 | L10 modules |
| 15:00–15:20 | A1 in-app architecture page (small; render SVGs once, commit them) |
| **15:20 Gate G1** | Core green? If not, cut wow layers entirely |
| 15:20–16:00 | One wow layer (section 4); a second only if you are clearly ahead |
| **16:00 Feature freeze** | Nothing new after this |
| 16:00–17:00 | L11 hardening audit |
| 17:00–18:00 | L12 release pack (H4, H5) |
| 18:00–20:30 | H6 video, writeup, Builder Center post |
| 20:30–22:00 | H7 submit with buffer |

If you skip sleep, the extra hours buy at most one more wow layer; they do not buy safety. A tired submission loses to a smaller, polished one.

---

## 4. Wow layers: choose by value per hour

| Layer | What the judge gets | Cost | Risk | Pick order |
| --- | --- | --- | --- | --- |
| **W1 Calibration** | Evidence behind the formula instead of invented constants; a credible "heuristic, fitted and backtested, limits stated" story | ~1.0 h | Low (offline script) | **1** |
| **W3 Text questions** | Interactive Q&A in Hindi and English with spoken answers, no mic needed | ~0.5 h | Low | **2** |
| **W2 Group view** | Scale story: one extension officer sees which of many households are at risk and who acted | ~1.0 h | Medium (needs synthetic data, clearly labelled) | 3 |
| **W5 Scheduler** | "Proactive" in the literal sense; EventBridge and a dead-letter queue | ~0.5 h | Low | 4 |
| **W4 Voice questions** | The most striking demo moment (speak Hindi, hear an answer) | ~1.5 h | **High** (formats, latency, permissions) | 5 |
| **W6 Bedrock phrasing** | "Gen-AI" tick; verified output | ~0.75 h | Medium, mostly invisible in the demo | 6 |

Recommended default: **W1 + W3**, then W2 if the clock allows. Do W4 only if you are well ahead at G1. Anything not built goes to the README roadmap, honestly.

---

## 5. Requirements and traceability

| ID | Requirement | Layers |
| --- | --- | --- |
| R1 | Compute an explained frost risk for a household's night | L2, L4, L5 |
| R2 | Advice and call scripts in Hindi and English, always with transcript | L3 |
| R3 | Voice output (Hindi audio) with graceful fallback to text | L6 |
| R4 | Household profile and assessment API with validation | L5 |
| R5 | Accessible web app usable by a stranger in 30 seconds | L7 |
| R6 | Closed loop: actions confirmed done or skipped | L8 |
| R7 | Live and replay data modes, replay always labelled | L4, L9 |
| R8 | Livestock and heater modules from the same engine | L10 |
| R9 | Credibility: fitted parameters, backtest, sourced facts | W1, L12 |
| R10 | Group view for scale | W2 |
| R11 | Questions by text and quick questions | W3 |
| R12 | Questions by Hindi speech | W4 |
| R13 | Scheduled 4 PM and 8 PM runs | W5 |
| R14 | Verified LLM phrasing | W6 |
| R15 | Security and privacy | all, audited in L11 |
| R16 | Reliability and graceful degradation | all, audited in L11 |
| R17 | Operations: logs, metrics, alarms, runbook | L1, L11 |
| R18 | Cost and sustainability | L1, L11 |
| R19 | Docs, demo pack, preflight, submission | L12 |
| R20 | Architecture flowcharts visible in the website (`/architecture`) and generated from `ARCHITECTURE.md` | A1 |

`docs/requirements.md` (created in L0) carries this table plus a "Test" and "Status" column that each layer updates.

---

## 6. Edge-case register (every E-ID must have a test where its layer says so)

**Time and data**
- **E1** "Tonight" anchoring: at 02:00, 06:59, 07:00, 12:00, 16:00, 20:00 the right night is chosen (before 07:00 it is still last evening's night).
- **E2** Windows cross midnight; all datetimes are timezone-aware `Asia/Kolkata` (Lambda runs in UTC; never use naive datetimes).
- **E3** Missing hourly values; fewer than 6 usable of the 9 hours; all missing.
- **E4** Units and impossible values: wind must be m/s; reject wind over 60 m/s, temperature outside −60..60, cloud outside 0..100.
- **E5** Weather API down, slow, 429, malformed, partial.
- **E6** Cache older than 12 hours is never used; cached data is labelled `cache`. DynamoDB TTL deletion lags, so reads must check expiry themselves.
- **E7** Replay fixture missing or invalid; replay never mixes with live.
- **E8** Coordinates outside the supported area (India bounding box 6–38 N, 68–98 E) are rejected; sea points rejected only if the provider returns no data.
- **E9** Warm nights: a warm location gets LOW and a calm "no cold risk tonight" message, with no alarmism and no livestock or heater advice.
- **E10** Multi-crop households: the most sensitive crop decides the level; per-crop lines are shown; no crops means no frost module but livestock and heater still work.
- **E11** Boundary equality and rounding: compare unrounded values; round only for display; negative and decimal temperatures are spoken correctly in Hindi (no minus sign in spoken text).
- **E12** Field position adjustment (`low_lying` makes the estimate colder by a bounded config amount) is bounded and tested.

**Input and security**
- **E13** Names: Devanagari, emoji, leading spaces, HTML or script strings, very long; stored as plain text, escaped on screen, never interpreted as SSML.
- **E14** Bad requests: empty body, invalid JSON, wrong types, extra fields, oversize, unknown route, wrong method: all return the error model, never a 500.
- **E15** Malformed ids return 400 or 404, never 500; ids of other households are indistinguishable from unknown ids.
- **E16** Abuse: household creation, call generation and questions are throttled; demo households expire (TTL 14 days); per-household daily counters (calls 50, questions 30) return 429.
- **E17** CORS preflight works for the allowed origins only; S3 bucket CORS allows presigned POST from the allowed origin.
- **E18** Presigned POST misuse: wrong content type, oversize, expired, client-chosen key.
- **E19** Prompt injection through questions or transcripts; out-of-scope requests (doses, medicines).
- **E20** Logs contain no PII, speech, transcripts, or full coordinates; errors expose no internals.

**Audio and voice**
- **E21** Polly failure or timeout; text over the character limit; content-hash cache; stored object keys, not URLs (sign on read, so URLs never expire in storage).
- **E22** Audio autoplay blocked or fails; slow network; transcript always visible.
- **E23** Microphone denied, absent, or page not on HTTPS; unsupported browser; recording empty or too long; silence.
- **E24** Recording format differs by browser (Chrome and Edge webm, Safari mp4 until 18.4, Firefox may produce ogg): detect with `MediaRecorder.isTypeSupported`, send the real container type, map it to the Transcribe `MediaFormat` (`webm`, `mp4`, `ogg`).
- **E25** Transcribe job slow (poll up to 45 s), FAILED, empty transcript, duplicate job names; cleanup of uploads and transcripts on every path.
- **E26** Typed input in Devanagari, English, and romanised Hindi ("aaj raat pala padega kya"); normalisation of case, punctuation and nukta variants.

**State and infrastructure**
- **E27** Idempotency: double clicks, retries and scheduler re-delivery create exactly one call item.
- **E28** Action state machine: done twice is a no-op; skipped after done is 409; unknown action is 404; an action id from another household is 404.
- **E29** DynamoDB: conditional-check failures handled, throttling retried, item size, manual TTL check on read.
- **E30** Cold start, Lambda timeout, and the 30-second API Gateway limit.
- **E31** Deploy edge cases: no hard-coded bucket names, account ids or regions; `CAPABILITY_IAM`; first deploy in a new account; arm64 wheels built in a container.

**Frontend and judge path**
- **E32** Next.js static export: `useSearchParams` needs a Suspense boundary; build-time API base; API down gives a friendly error; Hindi font fails to load; display times as IST regardless of device timezone.
- **E33** Judge path: a stranger opens the live URL in a private window, sees a one-click **Try the demo**, understands it in 30 seconds, and nothing depends on pre-seeded data (the page can create its own demo household). Two judges clicking at once cause no conflicts.
- **E34** Accessibility: colour-blind use, screen reader, 200 % zoom, reduced motion, focus management after dynamic updates, `lang` attributes.
- **E35** Honesty: replay banner, heuristic notice, "simulated call" label, and no claim without evidence.

**Architecture visibility**
- **E36** A diagram that no longer matches the system (drift): `scripts/verify_rules.py` compares routes and AWS services with `ARCHITECTURE.md`; unbuilt wow layers are removed or marked roadmap.
- **E37** A diagram image fails to load or the headless renderer is unavailable: the page shows the text version; committed SVGs mean the Amplify build needs no browser.
- **E38** A screen-reader or low-vision user cannot use an image-only diagram: every diagram has alt text, a numbered text description and a scrollable, keyboard-focusable region.

---

## 7. Layers

Format for every layer: **Delivers** (requirement IDs) · **Preconditions** · **Edge cases** · **Prompt** · **Acceptance** · **Smoke step** · **Verify** · **Handoff** · **Commit**.

---

### L0 — Foundation and contracts (local only)

**Delivers.** The skeleton of the working system: structure, tooling, contracts, ladder, handoff. R17 (start).
**AWS role.** AWS Solutions Architect with a staff-engineer mindset (contract-first design); decides by Operational Excellence and Reliability.
**Preconditions.** H0 done; empty repo cloned; `RULES.md`, `PROMPT.md`, `README.md` committed at the root.
**Edge cases.** E14, E31 (structure only).

````text
ROLE: Act as an AWS Solutions Architect with a staff-engineer mindset (contract-first design). Decide first by the Operational Excellence and Reliability pillar of the AWS Well-Architected Framework. The role never overrides RULES.md.
Layer 0. Read RULES.md and PROMPT.md sections 0, 5, 6. Create the foundation only; no AWS resources yet.

1. Structure exactly as ARCHITECTURE.md section 2 and RULES.md section 3. The repo root holds FOUR documents:
   README.md, PROMPT.md, RULES.md, ARCHITECTURE.md (commit all four; keep ARCHITECTURE.md's diagrams, mark
   unbuilt parts as roadmap). Also create scripts/verify_rules.py: it implements the AUTOMATIC checks listed in
   the "Verified by" column of RULES.md (import-boundary scan of domain/, IAM wildcard scan of template.yaml
   with comment exception, every layer in PROMPT.md has a ROLE: line, four root documents exist, banned-claim
   grep in README, commit timestamps inside the event window) and exits non-zero on failure; later layers
   extend it. Make `make check` call it. LICENSE (MIT), .gitignore (.aws-sam/, node_modules/, .env,
   __pycache__/, .next/, out/, coverage files), .editorconfig, .env.example (names only).
2. backend/pyproject.toml: Python 3.12; runtime: aws-lambda-powertools, pydantic>=2; dev: ruff, mypy,
   pytest, pytest-cov, hypothesis, moto, pip-audit, jsonschema. Configure ruff (line length 100), mypy
   (strict for domain and ports), pytest with coverage report. Pin versions.
3. Makefile targets: install, lint, type, test, check (backend and web), openapi (generate docs/openapi.json
   and web/src/api/schema.d.ts), build, deploy, smoke, preflight. `make check` must also fail if the
   generated openapi files are out of date (git diff --exit-code).
4. docs/ files, created from this repo's own text:
   - docs/requirements.md: copy the table from PROMPT.md section 5, add Test and Status columns.
   - docs/edge-cases.md: copy the register from PROMPT.md section 6, add Layer and Test columns.
   - docs/contracts.md: time semantics (night anchor rule and window from PROMPT.md E1 and E2), id format
     (uuid4), error model and codes (RULES.md section 7), enums (crop, animal, heater, level, data_source,
     action status, call kind), field limits, rounding rules, the list of environment variables and
     configuration (name, where set, default, secret or not). This file is the single source of truth.
   - docs/HANDOFF.md: header explaining its purpose and an empty "Entries" section.
   - docs/adr/0000-template.md.
5. Powertools APIGatewayHttpResolver with enable_validation=True in backend/src/hoarfrost/handlers/api.py
   with only GET /health. A script scripts/export_openapi.py writes docs/openapi.json from the resolver
   (if the installed Powertools version lacks schema generation, hand-maintain docs/openapi.json and add a
   test that every route in the resolver exists in the spec; record an ADR).
6. web/: Next.js latest stable, TypeScript strict, output 'export', ESLint with jsx-a11y, Prettier, Vitest.
   Generated types from docs/openapi.json via openapi-typescript. One placeholder page.
7. scripts/smoke.py: a runnable "smoke ladder". Takes --api URL (default http://localhost:8000 not needed
   yet). Steps are functions registered in order with names S1, S2, ...; prints a table of pass or fail with
   timing; exits non-zero if any step fails; supports --only and --skip-live flags. For now it contains no
   steps except a stub S0 "ladder runs". Later layers add steps; they never remove or weaken earlier ones.
8. .github/workflows/ci.yml: backend ruff, mypy, pytest; make openapi drift check; web lint, typecheck, test.
9. Commit an initial docs/adr/0002-architecture.md summarising RULES.md section 3.

No business logic. Run Verify and show output.
````

**Acceptance**
- [ ] `make check` passes from a fresh clone; CI green.
- [ ] `docs/contracts.md`, `requirements.md`, `edge-cases.md`, `HANDOFF.md` exist and are non-trivial.
- [ ] `make openapi` regenerates files with no diff; CI would fail on drift.

**Smoke step.** S0 (ladder runs).
**Verify.** `make check && python scripts/smoke.py --only S0`
**Handoff.** Record tool versions, region placeholder, how contracts are generated.
**Commit.** `feat(L0): foundation, contracts and smoke ladder`

---

### L1 — Walking skeleton deployed

**Delivers.** R17, R18 (start). A live, empty system with every quality gate running.
**AWS role.** AWS DevOps and Infrastructure Engineer (SAM, CloudFormation, IAM); decides by Security and Operational Excellence.
**Preconditions.** L0 green; H1 done (region ADR exists).
**Edge cases.** E17, E30, E31.

````text
ROLE: Act as an AWS DevOps and Infrastructure Engineer (SAM, CloudFormation, IAM). Decide first by the Security and Operational Excellence pillar of the AWS Well-Architected Framework. The role never overrides RULES.md.
Layer 1. Read RULES.md section 5. Deploy the walking skeleton.

template.yaml (AWS SAM):
- Parameters: StageName, AllowedOrigin (default http://localhost:3000), BudgetEmail, BudgetLimitUsd (5).
- AWS::Serverless::HttpApi with CORS limited to AllowedOrigin and http://localhost:3000, allowed
  methods and headers explicit, DefaultRouteSettings throttling (rate and burst) set.
- ApiFunction: python3.12, handler hoarfrost.handlers.api.handler, 512 MB, 15 s, Tracing Active,
  explicit LogGroup with 14 day retention. Architecture arm64 only if `sam build --use-container`
  works on this machine; otherwise x86_64 (ADR either way). No hard-coded names.
- One DynamoDB table (PK, SK strings), on-demand, TTL attribute "ttl", SSE.
- One S3 bucket: Block Public Access all four on, SSE, bucket policy denying non-TLS, CORS allowing only
  AllowedOrigin for GET, PUT and POST with needed headers, lifecycle rules: uploads/ and transcripts/ 1 day,
  audio/ 7 days.
- IAM for ApiFunction: only what exists today (basic Lambda logging plus tracing).
- AWS::Budgets::Budget for BudgetLimitUsd with an email notification at 80 percent actual spend.
- Outputs: ApiUrl, TableName, BucketName.
Handler: GET /health returns {"status":"ok","version":"0.1.0","region":<AWS_REGION>}. Errors use the
error model. Register every route in the OpenAPI export.
scripts/smoke.py: add S1 "health" (200, expected keys, request id header present) and S1b "unknown route
returns the error model with 404, wrong method returns 405 with the error model" (E14).
Run: sam validate --lint, sam build (--use-container if arm64), sam deploy --guided (stack name hoarfrost,
save samconfig.toml without secrets). Then make openapi, make check, python scripts/smoke.py --api <ApiUrl>.
````

**Acceptance**
- [ ] `GET {ApiUrl}/health` works from the internet; S1 and S1b pass.
- [ ] Bucket private, TLS only, CORS restricted; no wildcard IAM; budget created.
- [ ] CI green; `docs/runbook.md` stub lists the manual steps (Amplify, Bedrock access).

**Smoke step.** S1, S1b.
**Verify.** `sam validate --lint && sam build && sam deploy && python scripts/smoke.py --api "$API_URL"`
**Handoff.** Record ApiUrl, stack name, region, architecture decision, outputs.
**Commit.** `feat(L1): deployed walking skeleton with quality gates`

---

### L2 — Domain: time semantics and the frost risk engine

**Delivers.** R1. A pure, fully tested function from forecast hours to an explained risk.
**AWS role.** AWS Serverless Developer writing pure, testable domain code; decides by Reliability (correctness) and Operational Excellence.
**Preconditions.** L1 green.
**Edge cases.** E1, E2, E3, E4, E9, E10, E11, E12.

````text
ROLE: Act as an AWS Serverless Developer writing pure, testable domain code. Decide first by the Reliability (correctness) and Operational Excellence pillar of the AWS Well-Architected Framework. The role never overrides RULES.md.
Layer 2. Read RULES.md sections 3, 4, 9 and docs/contracts.md. Build ONLY the pure domain engine, test-first.

Files: domain/models.py, domain/timeutil.py, domain/risk.py, domain/config.py,
backend/config/thresholds.json, tests under backend/tests/unit/.

timeutil.py (pure, with a Clock port for "now"): night_anchor_date(now) per contracts (before 07:00 the
anchor is yesterday); night_window(anchor) = anchor 22:00 to anchor+1 07:00 in Asia/Kolkata; all
datetimes timezone-aware; reject naive datetimes.

Models (Pydantic v2, frozen): HourlyPoint(time, temp_2m_c, dew_point_c, cloud_cover_pct, wind_ms,
soil_temp_c optional; any field except time may be None; validators for E4 ranges).
RiskLevel(HIGH, WATCH, LOW, INSUFFICIENT_DATA). CropClass(sensitive, moderate, hardy).
Assessment(level, worst_hour, t_ground_c, t_2m_c, cloud_pct, wind_ms, dew_point_c, threshold_c,
margin_c, uncertain, visible_frost_likely, usable_hours, window_start, window_end, per_crop[], inputs[],
rules_version, params_version).

Math (docstring with units):
 delta_rad = A * (1 - cloud/100) * max(0, 1 - wind/B)  with A=3.0 and B=4.0 loaded from config
 (calibration may replace them in W1)
 t_ground = t_2m - delta_rad - site_adjust_c   (site_adjust_c from field position: flat 0, low_lying
 value from config, capped at 2.0)
 HIGH if t_ground <= threshold; WATCH if <= threshold + 1.5; else LOW. Compare unrounded values.
 Worst hour = lowest t_ground. Ignore hours missing temp, cloud or wind. Fewer than 6 usable hours of the 9
 gives INSUFFICIENT_DATA (never guess).
 uncertain = abs(t_ground - threshold) < 1.0. visible_frost_likely = HIGH and dew_point <= 0.
 Warm night rule (E9): if the minimum t_2m in the window is above threshold + 6.0, level is LOW and
 a flag cold_risk=False is set so downstream copy says there is no cold risk tonight.
 Multi-crop (E10): assess each crop class; overall level is the worst; per_crop lists each; no crops gives
 per_crop empty and overall level taken as LOW for the frost module with frost_module_active=False.

Config: thresholds.json holds crop class thresholds (sensitive 1.0, moderate 0.0, hardy -2.0), A, B, calf
trigger 7.0, heater trigger 10.0, low_lying adjustment 1.0, plus "reviewed": false, "source": "TODO",
"params_version". Loader validates with Pydantic and fails loudly.

Tests first: night_anchor table (E1) for 02:00, 06:59, 07:00, 12:00, 16:00, 20:00 and a month boundary;
naive datetime rejected (E2); example table for clear calm, cloudy, windy, boundaries at exactly
threshold and threshold+1.5 (E11); missing values and 5 or fewer usable hours (E3); impossible values
rejected (E4); warm night (E9), multi-crop and no-crop (E10), low_lying adjustment bounded (E12);
hypothesis properties: t_ground <= t_2m when site_adjust >= 0; more cloud never lowers t_ground; more
wind never lowers it; deterministic; level monotone in threshold.
No network, no AWS, no clock inside functions. mypy --strict clean. Domain coverage at least 95 percent.
````

**Acceptance**
- [ ] All tests pass; domain coverage ≥ 95 %; mypy strict clean.
- [ ] `INSUFFICIENT_DATA` returned instead of guessing; warm-night path returns LOW with `cold_risk=False`.
- [ ] `thresholds.json` flagged `reviewed: false`.

**Smoke step.** None (pure domain); the unit suite is the gate.
**Verify.** `cd backend && pytest tests/unit -q --cov=src/hoarfrost/domain --cov-report=term-missing && mypy --strict src/hoarfrost/domain`
**Handoff.** Record public functions and their signatures, the config keys, the rounding policy.
**Commit.** `feat(L2): time semantics and frost risk engine`

---

### L3 — Domain: advice and Hindi call copy

**Delivers.** R2.
**AWS role.** AWS Serverless Developer with a localisation and accessibility focus; decides by Reliability and Operational Excellence.
**Preconditions.** L2 green.
**Edge cases.** E11, E13, E21 (text length), E35.

````text
ROLE: Act as an AWS Serverless Developer with a localisation and accessibility focus. Decide first by the Reliability and Operational Excellence pillar of the AWS Well-Architected Framework. The role never overrides RULES.md.
Layer 3. Read RULES.md sections 1, 6, 8. Build advice selection and call copy, test-first.

Files: backend/config/advice.json, domain/advice.py, domain/numbers_hi.py, i18n/hi.py, i18n/en.py,
backend/config/banned_terms.json, tests.

advice.json: each action has a stable id, module, level, rank, Hindi text, English text. Top-level
"reviewed_by": null, "version", and per-action "basis" (a short source note). Frost HIGH: 1 light
irrigation this evening, 2 cover seedlings and vegetables with straw or polythene. Frost WATCH: keep
covers ready, re-check at 10 PM. LOW: no action. Do NOT include smoke or burning advice (it is not
supported by the frost-protection sources and adds fire and air-pollution risk). Leave structure ready for
livestock and heater (L10).

numbers_hi.py: render temperatures for speech: negative values as "zero se N degree neeche" in Devanagari,
zero as "shunya degree", decimals rounded to whole degrees for speech; never emit the characters "-" or the
minus sign or the degree sign in spoken text (E11). Tests for -3.4, -0.5, 0, 0.4, 1.5, 12.

advice.py: select_actions(module, level); render_call(assessment, household, kind) returns CallScript
(text_hi, text_en, actions, numbers_used, cold_risk). At most 3 sentences and 320 Hindi characters.
Slots: name, crop, time window, rounded ground temperature. Name handling (E13): treat as plain text;
strip control characters; truncate at 40 characters; never interpret markup. If uncertain, add the
10 PM re-check line. If INSUFFICIENT_DATA say so and give no frost advice. If cold_risk is False say
there is no cold risk tonight.

Tests: every action has non-empty Hindi and English and a unique id; no unfilled slot patterns; numbers in
text equal the assessment; length caps; Hindi text mostly Devanagari; banned-terms test (doses, pesticide,
medicine words) over all copy; INSUFFICIENT_DATA safe message; names with emoji, HTML, 200 characters,
Devanagari, and leading spaces; no "<" or "&" reaches the speech text unescaped.
English transcript is always produced. Mark Hindi unreviewed until reviewed_by is set.
````

**Acceptance**
- [ ] Tests pass; rendered scripts are sensible for HIGH, WATCH, LOW, INSUFFICIENT_DATA and warm night.
- [ ] No smoke or burning advice; no minus or degree sign in spoken text.
- [ ] `reviewed_by` is `null` until H4.

**Smoke step.** None yet.
**Verify.** `cd backend && pytest tests/unit -q && make check`
**Handoff.** List action ids, copy structure, banned-terms file location.
**Commit.** `feat(L3): advice table and Hindi call scripts`

---

### L4 — Adapter: weather provider, cache semantics, replay fixtures

**Delivers.** R1 (data), R7 (replay data). 
**AWS role.** AWS Integration and Reliability Engineer (timeouts, caching, graceful degradation); decides by Reliability and Performance Efficiency.
**Preconditions.** L2 green. **H3** (run the fetch script for a cold night; choose default demo location).
**Edge cases.** E4, E5, E6, E7, E8.

````text
ROLE: Act as an AWS Integration and Reliability Engineer (timeouts, caching, graceful degradation). Decide first by the Reliability and Performance Efficiency pillar of the AWS Well-Architected Framework. The role never overrides RULES.md.
Layer 4. Read RULES.md sections 3, 5.3, 9. Build the weather port and adapters, test-first.

ports/weather.py: Protocol WeatherProvider.get_window(lat, lon, anchor_date) returns WeatherResult(points,
source in {live, cache, replay}, fetched_at, label). ports/clock.py already exists from L2.

adapters/open_meteo.py: hourly temperature_2m, dew_point_2m, cloud_cover, wind_speed_10m,
soil_temperature_0cm with wind_speed_unit=ms, timezone=Asia/Kolkata, past_days=1, forecast_days=3 so the
whole 22:00 to 07:00 window is always inside the arrays whatever the hour of the day. 3 s timeout, at most
2 retries with exponential backoff and jitter, 429 and 5xx retried, 4xx not. Validate with Pydantic; reject
unit or range violations (E4). Raise UpstreamUnavailable on failure. Round coordinates to 2 decimals in
requests. Supported area check (E8) happens in the domain validation, not here.

adapters/replay.py: loads backend/tests/fixtures/replay_*.json with metadata (id, label, location, night date,
source URL, fetched_at) and the hourly arrays; validates them; missing or invalid fixture raises NotFound
(E7). Replay never falls through to live.

domain or port rule (E6): a CacheEntry has fetched_at and expires_at; callers treat expired as absent.
A CachingProvider decorator uses a Cache port (implemented in L5): cache hit under 12 hours old returns
source "cache"; live failure with a valid cache returns the cache; no cache and failure raises.

scripts/fetch_replay.py (human-run, not in tests): downloads a night from the Open-Meteo historical archive
API for --lat --lon --date --label and writes the fixture. scripts/pick_demo_location.py: prints tonight's
forecast low and a quick engine level for a list of cold-belt candidate points so you can choose the default
live demo location whose real forecast is cold (H3). Do not run either in CI.

Tests (recorded sample responses in fixtures, no network): retry counts and backoff; 429 then success; timeout;
malformed JSON; wind accidentally in km/h rejected; None values preserved; window fully covered at 02:00 and
16:00; cache expiry boundary at exactly 12 hours; replay loader errors; one contract test marked `network`
skipped in CI.
````

**Acceptance**
- [ ] Unit tests pass without network; boundary and retry behaviour tested.
- [ ] At least one replay fixture of a genuinely cold night exists and the engine returns HIGH on it (if not, choose another night; never tune the formula to fit).
- [ ] Default demo location chosen and recorded in `docs/adr/` with tonight's real forecast low.

**Smoke step.** None yet (adapter only).
**Verify.** `cd backend && pytest tests -q -m "not network"`; human runs `python scripts/fetch_replay.py ...` and `python scripts/pick_demo_location.py`.
**Handoff.** Record fixture ids, chosen demo location and why, cache rules.
**Commit.** `feat(L4): weather provider, cache rules and replay fixtures`

---

### L5 — Persistence and API: households and tonight assessment

**Delivers.** R1, R4, R15, R16.
**AWS role.** AWS Serverless Data Engineer (DynamoDB single-table design, API Gateway, Lambda Powertools); decides by Security, Reliability and Cost Optimisation.
**Preconditions.** L1, L3, L4 green.
**Edge cases.** E1, E6, E8, E13, E14, E15, E16, E20, E29, E30.

````text
ROLE: Act as an AWS Serverless Data Engineer (DynamoDB single-table design, API Gateway, Lambda Powertools). Decide first by the Security, Reliability and Cost Optimisation pillar of the AWS Well-Architected Framework. The role never overrides RULES.md.
Layer 5. Read RULES.md sections 3, 5.2, 5.3, 7 and docs/contracts.md. Build the Store port, the DynamoDB
adapter and the API.

Single table (document in docs/architecture.md):
- PK HH#{id}, SK PROFILE (ttl 14 days: demo households expire)
- PK HH#{id}, SK ASSESS#{anchor}#{kind} (ttl 7 days)
- PK CACHE#{lat},{lon}, SK FORECAST#{anchor} (ttl 12 hours, but readers still check expiry: E6, E29)
- PK INDEX#HOUSEHOLDS, SK HH#{id}
- PK HH#{id}, SK COUNTER#{yyyymmdd}#{name} for daily caps (calls 50, questions 30; ttl 2 days)
Reserve CALL#, ACTION#, JOB# shapes for later layers.
ports/store.py plus adapters/dynamo_store.py and adapters/memory_store.py (test fake). Every read checks the
item's ttl itself. Conditional writes for creation and idempotency; handle ConditionalCheckFailed explicitly;
retry throttling with backoff.

Routes (thin handlers; Pydantic validation; unknown fields rejected; body cap 256 KB):
- POST /households -> 201 {household_id}. first_name 1..40 chars (E13: plain text, control chars stripped),
  language "hi-IN", lat/lon inside the supported area (E8) rounded to 2 decimals, crops 0..5 (enum),
  animals (enum list), heater_type (enum), field_position (flat or low_lying), optional group (slug).
- GET /households/{id}; malformed id gives 400, unknown gives 404 (E15).
- GET /tonight/{id} -> assessment, advice, data_source, inputs snapshot, window, warnings[] (e.g. stale
  cache). Uses CachingProvider(OpenMeteo). Weather failing with no cache returns INSUFFICIENT_DATA with an
  explanation, still 200, never 500.
Errors use the error model with stable codes. Handlers log request_id and a hashed household ref only (E20).
Throttling stays at API Gateway; daily counters return 429 (E16).
Infrastructure: add routes to the OpenAPI export, grant only dynamodb:GetItem, PutItem, UpdateItem, Query,
DeleteItem on the table ARN; confirm no wildcard. Regenerate docs/openapi.json and web types (make openapi).

Smoke steps to add:
 S2 create household (valid) 201; invalid payloads (empty, wrong types, extra field, oversize, outside
    India, emoji and HTML name) return 400 with the error model, never 500.
 S3 GET household 200 and 404 and 400 (malformed id).
 S4 GET tonight with the default demo location returns 200 with data_source live or cache and explained
    numbers.
Tests: handler tests with the in-memory store and a fake weather provider; moto adapter test; TTL expiry
honoured when the item is still physically present; counters; conditional write races; weather-down paths.
Deploy and run the ladder against the live API.
````

**Acceptance**
- [ ] Create → get → tonight works on the **deployed** API; S2–S4 pass.
- [ ] Every invalid input in E13–E15 returns 400/404 with the error model.
- [ ] Expired-but-present items are treated as absent (tested); no PII in logs (tested by log capture).
- [ ] IAM statements list explicit actions and the table ARN.

**Smoke step.** S2, S3, S4.
**Verify.** `make check && make openapi && sam build && sam deploy && python scripts/smoke.py --api "$API_URL"`
**Handoff.** Record key schema, routes, counters, error codes used.
**Commit.** `feat(L5): households and tonight assessment API`

---

### L6 — Voice out: Polly audio cached in S3

**Delivers.** R3.
**AWS role.** AWS AI Services Engineer (Amazon Polly, S3 presigned URLs); decides by Security, Performance Efficiency and Cost Optimisation.
**Preconditions.** L5 green; H1 confirmed Kajal neural hi-IN.
**Edge cases.** E13 (plain text only), E21, E22 (server side), E27.

````text
ROLE: Act as an AWS AI Services Engineer (Amazon Polly, S3 presigned URLs). Decide first by the Security, Performance Efficiency and Cost Optimisation pillar of the AWS Well-Architected Framework. The role never overrides RULES.md.
Layer 6. Read RULES.md sections 5.3 to 5.6. Build speech synthesis and the call endpoint.

ports/speech.py Protocol Synthesizer.synthesize(text, lang) -> bytes (mp3).
adapters/polly.py: Polly voice Kajal, neural engine, LanguageCode hi-IN, OutputFormat mp3, TextType "text"
(never SSML, so names cannot inject markup). 5 s timeout, bounded retries. Reject text over a configured limit
(default 1500 characters) before calling.
adapters/audio_cache.py: key audio/{sha256(voice|engine|text)}.mp3; if present skip synthesis. Store only
KEYS in items; generate a presigned GET URL (15 minutes) every time a response is built (E21).

Route POST /calls/{household_id}/run body {"kind":"4pm"|"8pm"} (optional "scenario" arrives in L9):
- builds the CallScript from tonight's assessment (L3), synthesises or reuses audio, stores CALL#{anchor}#{kind}
  with conditional write (idempotent: same household, anchor, kind returns the existing call: E27).
- Response: call_id, kind, text_hi, text_en, actions[] (each with action_id), audio_url or null,
  audio_status "ready"|"unavailable", data_source, simulated: true, generated_at.
- If Polly fails: audio_url null, audio_status "unavailable", text intact, metric FallbackUsed{reason=polly}.
Create ACTION#{id} items for each action with status "pending" (used in L8).
IAM: polly:SynthesizeSpeech (comment why it cannot be scoped), S3 GetObject and PutObject on audio/ only.

Smoke steps: S5 run 4pm call returns text_hi with Devanagari and text_en; run again returns the same call_id
(idempotent); audio_status ready or unavailable accepted but must be one of the two; audio URL (when ready)
responds 200 with an audio content type.
Tests: fake synthesizer; cache hit avoids second synthesis; failure path; idempotency under concurrent calls;
text limit; names with markup do not change the audio text beyond escaping; URL regenerated per response.
Deploy and listen to the audio.
````

**Acceptance**
- [ ] Hindi audio plays in a browser; second request does not re-synthesise (metric or log).
- [ ] Polly forced to fail still returns transcripts with `audio_status: "unavailable"`.
- [ ] Items store keys, not URLs; URLs expire in 15 minutes.

**Smoke step.** S5.
**Verify.** `make check && sam deploy && python scripts/smoke.py --api "$API_URL"`
**Handoff.** Record audio key scheme, call item shape, action creation.
**Commit.** `feat(L6): Hindi voice alerts with cached Polly audio`

---

### L7 — Frontend shell and the judge path

**Delivers.** R5.
**AWS role.** AWS Amplify Hosting frontend engineer and accessibility specialist (WCAG 2.2 AA); decides by Performance Efficiency, Security headers and Accessibility.
**Preconditions.** L6 green.
**Edge cases.** E22, E32, E33, E34, E35.

````text
ROLE: Act as an AWS Amplify Hosting frontend engineer and accessibility specialist (WCAG 2.2 AA). Decide first by the Performance Efficiency, Security headers and Accessibility pillar of the AWS Well-Architected Framework. The role never overrides RULES.md.
Layer 7. Read RULES.md sections 4 and 6. Build the web UI. No backend changes except bug fixes.

Pages (static export; client components; NEXT_PUBLIC_API_BASE read at build time):
- "/" (the JUDGE PATH): two-sentence pitch; the honest notice "Heuristic estimate, not a validated
  agronomic model; the call is simulated in this app"; a prominent button "Try the demo" that, with no
  login and no pre-seeded data, creates a demo household (Ramesh: potato, calf, charcoal heater, default demo
  location from the L4 ADR) through POST /households and navigates to the tonight page; skeleton and message
  while the first request wakes the backend; friendly error with Retry if the API is down (E32, E33).
- "/tonight" (query param hh; wrap useSearchParams in Suspense for the static export): ProfileCard,
  TonightPanel, CallPlayer.
TonightPanel: risk level as text plus icon (not colour alone); a numbers table (cloud cover, wind, 2 m
temperature, estimated ground temperature, threshold, margin, night window in IST); a plain "why" sentence
built from those numbers; data_source badge; the heuristic notice.
CallPlayer: button "Play evening voice alert" calls POST /calls/{id}/run; <audio controls> with no autoplay;
if play() is rejected or the audio fails show a message and keep the transcript; Hindi (lang="hi") and
English (lang="en") transcripts always visible; audio_status "unavailable" explained plainly.
Accessibility (RULES.md section 6, all MUST): landmarks, skip link, visible focus, contrast, 44 px targets, 200 %
zoom and 320 px width, aria-live status region and focus moved to results after updates, reduced motion,
Noto Sans Devanagari with a fallback stack, labels, friendly errors, times shown in IST regardless of device
timezone, escape all user-provided text.
Performance and security: initial JS under 150 KB gzip; no dangerouslySetInnerHTML; security headers in
amplify.yml (CSP starts in Report-Only if it conflicts with Next's inline bootstrap script; record the
decision in an ADR); no secrets in the bundle.

Tests: Vitest components (loading, success, error, unavailable audio); Playwright main flow with a mocked API
and a second run against the real API in the smoke ladder; @axe-core/playwright with zero serious or critical
violations on "/" and "/tonight"; test names with emoji and Devanagari render safely.
Push, then HUMAN GATE H2: connect Amplify, set NEXT_PUBLIC_API_BASE, rebuild, update AllowedOrigin in the
stack and redeploy.
````

**Acceptance**
- [ ] **30-second test:** in a private window on a phone, a person who has not seen the video can reach the tonight page and play the alert in under 30 seconds.
- [ ] axe zero serious/critical; Lighthouse accessibility ≥ 95; bundle budget met; no console errors.
- [ ] Works if no household exists beforehand; two tabs at once cause no errors.

**Smoke step.** S6: the Playwright flow against the live API (marked `--skip-live` capable).
**Verify.** `cd web && npm run lint && npm run typecheck && npm test && npx playwright test && npm run build`
**Handoff.** Record page routes, component names, Amplify settings, CSP decision.
**Commit.** `feat(L7): accessible web app with one-click judge path`

---

### L8 — Closed loop: confirm actions

**Delivers.** R6.
**AWS role.** AWS Serverless Developer (idempotent writes, state transitions); decides by Reliability and Security.
**Preconditions.** L6 and L7 green.
**Edge cases.** E27, E28, E34.

````text
ROLE: Act as an AWS Serverless Developer (idempotent writes, state transitions). Decide first by the Reliability and Security pillar of the AWS Well-Architected Framework. The role never overrides RULES.md.
Layer 8. Read RULES.md sections 5.3, 6, 7. Build the action state machine.

Domain: ActionStatus pending -> done or skipped. Re-sending the same status is a no-op (200). Changing from
done to skipped or the reverse returns 409 code "invalid_transition". Unknown action id or an action id that
belongs to another household returns 404 (E28).
Route: POST /actions/{household_id}/{action_id}/confirm body {"status":"done"|"skipped"}. Updates with a
conditional write; metric ActionsConfirmed. GET /tonight and call responses include each action's current
status and a summary count.
UI: for each action "Done" and "Skip" buttons with aria-pressed, optimistic update with rollback on error,
an aria-live "Saved" message, focus stays on the pressed button, and a summary "2 of 3 actions done"
(text, not colour). The button labels have Hindi and English text.

Smoke step S7: confirm done -> 200; repeat -> 200 same state; done to skipped -> 409; unknown id -> 404;
another household's action id -> 404; summary count correct.
Tests: state machine table; concurrency (two simultaneous confirms); handler tests; component tests;
Playwright flow; axe.
````

**Acceptance**
- [ ] S7 passes live; summary line and live-region message work with a screen reader.
- [ ] Reloading the page keeps the states.

**Smoke step.** S7.
**Verify.** `make check && sam deploy && python scripts/smoke.py --api "$API_URL"`
**Handoff.** Record transitions table and codes.
**Commit.** `feat(L8): closed-loop action confirmation`

---

### L9 — Live and replay modes, labelled

**Delivers.** R7.
**AWS role.** AWS Site Reliability Engineer (data-source modes, observability); decides by Reliability and Operational Excellence.
**Preconditions.** L4 fixture exists; L7 and L8 green.
**Edge cases.** E7, E33, E35.

````text
ROLE: Act as an AWS Site Reliability Engineer (data-source modes, observability). Decide first by the Reliability and Operational Excellence pillar of the AWS Well-Architected Framework. The role never overrides RULES.md.
Layer 9. Read RULES.md section 1 (honesty). Build mode selection.

Backend: GET /scenarios lists replay fixtures (id, label, place, night date). GET /tonight and
POST /calls accept optional "scenario" id; unknown id returns 404; replay never falls back to live (E7).
Every response carries data_source ("live"|"cache"|"replay") and scenario metadata. Scenario is per request,
never stored globally.
UI: a mode selector (Live now / each recorded night). When replay is active show a persistent banner
(role="status") at the top: "Replay of a recorded night: <place>, <date>. Not live data.", plus an icon and a
border (not colour alone), and repeat the label at the top of the transcript and in the page title. The
demo flow in the README and video starts in Live mode at the default cold demo location and switches to
replay for the guaranteed HIGH night.

Smoke step S8: scenarios list non-empty; tonight with scenario returns data_source "replay" and level HIGH
(the fixture was chosen for this); unknown scenario 404; live mode still works.
Tests: banner is present whenever data_source is replay (component and Playwright); replay output equals the
fixture; no state leaks between requests.
````

**Acceptance**
- [ ] A HIGH-risk night is available on demand and cannot be mistaken for live data.
- [ ] Live mode still works if the weather API is down (cache or insufficient-data message).

**Smoke step.** S8.
**Verify.** `make check && sam deploy && python scripts/smoke.py --api "$API_URL"`
**Handoff.** Record scenario ids and labels.
**Commit.** `feat(L9): labelled live and replay modes`

---

### L10 — Modules: livestock and heater nudge

**Delivers.** R8.
**AWS role.** AWS Serverless Developer extending a rules engine through configuration; decides by Reliability and Operational Excellence.
**Preconditions.** L9 green.
**Edge cases.** E9, E10, E35.

````text
ROLE: Act as an AWS Serverless Developer extending a rules engine through configuration. Decide first by the Reliability and Operational Excellence pillar of the AWS Well-Architected Framework. The role never overrides RULES.md.
Layer 10. Read RULES.md sections 1, 3, 4. Add modules as configuration plus a small rule each.

Introduce a module registry in domain (name -> Rule). Frost exists. Add:
- livestock: active when animals include a calf (or similar enum) and the night minimum t_2m in the window is
  at or below the calf trigger. Actions in advice.json: bring calves inside; dry bedding and a windbreak; warm
  drinking water.
- heater: used for kind "8pm"; active when heater_type is charcoal, coal or wood and the night minimum t_2m is
  at or below the heater trigger. Actions: never sleep with a charcoal or coal heater in a closed room; keep a
  window slightly open. Calm tone; no medical claims.
Active modules derive from the profile, not from user input. The response lists each module with its level
and actions. Hindi and English copy added to advice.json, marked unreviewed. Warm-night rule (E9) silences
livestock and heater.
UI: one section per active module using the same components; shared numbers table; no duplicated logic.
Smoke step S9: Ramesh in replay with kind 8pm includes frost, livestock and heater sections; a wheat-only
household without animals or heater shows only frost; a warm-location household shows no cold risk and no
modules.
Tests: module activation table; extensibility test (a dummy module can be registered without editing others);
banned-terms test on new copy; component tests; Playwright flow.
````

**Acceptance**
- [ ] S9 passes live; no module appears on a warm night.
- [ ] Adding a module needs only a rule, config and copy.

**Smoke step.** S9.
**Verify.** `make check && sam deploy && python scripts/smoke.py --api "$API_URL"`
**Handoff.** Record module registry and activation rules.
**Commit.** `feat(L10): livestock and heater modules`

---

### A1 — In-app architecture page (flowcharts inside the website)

**Delivers.** R20. The architecture is visible **inside the product**, not only in the repo: a judge can open `/architecture` and see how the system works.
**AWS role.** AWS Solutions Architect and technical author (architecture documentation); decides by Operational Excellence.
**Preconditions.** L7 green (web shell exists); `ARCHITECTURE.md` exists at the repo root (created in L0 as a skeleton, filled as layers land). Do this layer **after L10** so every built service is in the diagrams.
**Edge cases.** E36 (a diagram that no longer matches the system), E37 (diagram image fails to load), E38 (screen-reader user cannot read an image).

````text
ROLE: Act as an AWS Solutions Architect and technical author (architecture documentation). Decide first by the Operational Excellence pillar of the AWS Well-Architected Framework. The role never overrides RULES.md.
Layer A1. Read RULES.md sections 3, 6 and 7 and ARCHITECTURE.md in full.

Goal: ship the architecture flowcharts inside the web app at /architecture, generated from ARCHITECTURE.md so
there is one source of truth.
1. ARCHITECTURE.md: update every diagram so it shows exactly what is BUILT today. Wow layers not built are
   removed from the diagrams or marked "roadmap" in the legend; do not draw services that do not exist (H-10).
2. scripts/render_diagrams.sh: extract each ```mermaid block from ARCHITECTURE.md (in order), render it with
   @mermaid-js/mermaid-cli (a dev tool only; never a runtime dependency), and write
   web/public/architecture/01-system-context.svg ... NN-*.svg plus web/public/architecture/index.json with, for
   each diagram: file, title, a one-sentence summary, and a numbered text description (the nodes in reading
   order). If mmdc cannot run (headless browser missing), pass --no-sandbox via a puppeteer config; if it still
   fails, hand-write simple SVGs for the three most important diagrams (system context, judge path, degradation)
   and record an ADR. Commit the generated SVGs so the Amplify build needs no browser.
3. web page /architecture (static route, client component, no new heavy dependency; Mermaid itself MUST NOT be
   bundled): a heading, a short intro, a table of contents, and for each diagram an <img> with alt text equal
   to its summary, inside a scrollable region that is keyboard focusable, with a "Text version" disclosure
   (<details>) containing the numbered description from index.json. Pinch zoom works; at 320 px the diagram
   scrolls horizontally inside its own region without breaking the page. Show a "Last generated from
   ARCHITECTURE.md at <commit>" line from build-time data. Link to the page from the home footer and from the
   tonight page footer ("How it works").
4. Failure behaviour (E37): if an image fails to load, show its text version instead.
5. Drift guard (E36): scripts/verify_rules.py (extend it) fails if (a) any route in docs/openapi.json is not
   named in ARCHITECTURE.md, (b) any AWS service used in template.yaml (Lambda, ApiGateway, DynamoDB, S3,
   Scheduler, SQS, Polly, Transcribe, Bedrock) is missing from the system-context diagram, or (c) the SVG files
   are older than ARCHITECTURE.md (compare content hash stored in index.json).
6. Tests: Vitest renders the page from a fixture index.json; Playwright opens /architecture, checks every image
   has alt text and every "Text version" opens; axe zero serious or critical violations; initial JS budget
   unchanged for "/" and "/tonight" (the new route is code-split).
7. Update README (architecture section links to ARCHITECTURE.md and the live /architecture URL) and smoke S15.
````

**Acceptance**
- [ ] `/architecture` loads on the live site, shows every diagram, and each has a text version.
- [ ] `python scripts/verify_rules.py` passes and fails when a route is removed from `ARCHITECTURE.md` (prove it once).
- [ ] axe clean; budget for the main flow unchanged; works at 320 px and 200 % zoom.

**Smoke step.** S15: GET `/architecture` returns 200 and `index.json` lists every SVG that exists.
**Verify.** `bash scripts/render_diagrams.sh && python scripts/verify_rules.py && cd web && npm run build && npx playwright test architecture`
**Handoff.** Record the render command, the hash rule, and which diagrams are shown.
**Commit.** `feat(A1): in-app architecture page generated from ARCHITECTURE.md`

---

### G1 — Gate at 15:20: core readiness

Stop and check before any wow layer:

- [ ] `make check` green, CI green, smoke ladder S0–S9 and S15 green against the deployed API, `python scripts/verify_rules.py` green, `ARCHITECTURE.md` matches what is built.
- [ ] Judge path works in a private window on a phone (L7 acceptance).
- [ ] `docs/HANDOFF.md` has an entry for every layer.

If any box is unchecked, **skip the wow layers** and go to L11. Otherwise pick up to two layers from section 4.

---

### W1 — Calibration and backtest evidence (wow)

**Delivers.** R9. Replaces invented constants with fitted ones and states the limits.
**AWS role.** AWS Data Scientist (reproducible offline calibration, honest uncertainty); decides by Operational Excellence and Cost Optimisation.
**Preconditions.** G1 passed.
**Edge cases.** E4, E11, E35.

````text
ROLE: Act as an AWS Data Scientist (reproducible offline calibration, honest uncertainty). Decide first by the Operational Excellence and Cost Optimisation pillar of the AWS Well-Architected Framework. The role never overrides RULES.md.
Layer W1. Read RULES.md sections 1 and 10. Build an offline calibration and backtest, no new AWS resources.

scripts/calibrate.py (human-run; network allowed locally, never in CI): for a list of at least 6 cold-belt
points across India (committed in scripts/calibration_points.json) and the last 3 winters (December to
February), download hourly archive data from Open-Meteo: temperature_2m, cloud_cover, wind_speed_10m (m/s),
soil_temperature_0cm. Use the 22:00 to 07:00 window. Observed difference d = t_2m - soil_temperature_0cm
(a MODELLED SURFACE PROXY, not a measured grass temperature; say so everywhere).
Fit A in [0, 6] and B in [1, 10] by grid search to minimise squared error of
 d_hat = A * (1 - cloud/100) * max(0, 1 - wind/B).
Report: sample counts, fitted A and B, RMSE and bias for the fitted and the default (3.0, 4.0) parameters, and a
confusion table for "t_ground <= 0" nights (proxy observed versus predicted by t_2m alone and by the model),
with precision and recall. Write backend/config/calibration.json (params, data window, points, sample sizes,
metrics, caveats, generated_at) and docs/calibration.md with the table and the limits (proxy is not ground
truth; reanalysis resolution; no field validation; microclimate and cold-air drainage ignored).
Decision rule written in the script: adopt fitted parameters only if RMSE improves over the defaults by at
least 5 percent AND the fit is not at the bounds; otherwise keep defaults and say so in docs/calibration.md.
Update thresholds.json params_version and the engine config loader to read A and B from calibration.json when
adopted; add a test that the engine output changes only through config.
Do not tune anything to make the demo night look better.
````

**Acceptance**
- [ ] `docs/calibration.md` shows real numbers, the decision, and honest limits.
- [ ] Engine tests still pass; `params_version` appears in assessments.
- [ ] README "Known limits" mentions the proxy caveat.

**Smoke step.** Existing steps remain green; `S4` shows `params_version`.
**Verify.** `python scripts/calibrate.py && cd backend && pytest -q && make check`
**Handoff.** Record fitted values, decision, caveats.
**Commit.** `feat(W1): calibrated parameters and backtest evidence`

---

### W2 — Group view for scale (wow)

**Delivers.** R10. One extension officer sees many households.
**AWS role.** AWS Serverless Developer building multi-tenant read views; decides by Security and Performance Efficiency.
**Preconditions.** G1 passed; L5 groups field exists.
**Edge cases.** E13, E16, E20, E35.

````text
ROLE: Act as an AWS Serverless Developer building multi-tenant read views. Decide first by the Security and Performance Efficiency pillar of the AWS Well-Architected Framework. The role never overrides RULES.md.
Layer W2. Read RULES.md sections 5.2 and 1. Add a read-mostly group overview.

Data: households may carry "group" (random token or the slug "demo-district"). INDEX#GROUP#{group} items
enumerate members. Seed scripts/seed_demo_group.py creates 40 SYNTHETIC households (synthetic: true, invented
first names, coarse locations across 4 cold-belt points, mixed crops, animals and heaters) in the group
"demo-district"; every response and page labels them synthetic.
Routes: GET /groups/{group}/overview returns counts by level, the at-risk list sorted by level then margin
(first name, coarse place label, level, margin, action completion x of y), and a confirmation rate; reads
stored assessments only. POST /groups/{group}/refresh fans out assessments for up to 50 households, reusing
cached forecasts per rounded location, isolating per-household failures (continue, count, metric), capped by
the daily counter. No raw coordinates in responses (use a place label). Throttled.
UI: "/officer?group=demo-district": a banner "Synthetic demo data", summary tiles (text plus number), an
accessible sortable table with headers and captions, a Refresh button with aria-live progress, and the
confirmation rate. Never colour alone.
Smoke step S10: refresh completes within the cap; overview counts add up to the member count; no coordinates
or ids leak; unknown group 404.
Tests: fan-out isolation; cap; counts; labels; axe on the page.
````

**Acceptance**
- [ ] Overview works with 40 synthetic households and is clearly labelled synthetic.
- [ ] One failing household does not break the refresh; no coordinates in responses.

**Smoke step.** S10.
**Verify.** `python scripts/seed_demo_group.py && python scripts/smoke.py --api "$API_URL"`
**Handoff.** Record group index shape and caps.
**Commit.** `feat(W2): synthetic group overview for extension officers`

---

### W3 — Questions by text and quick questions (wow)

**Delivers.** R11.
**AWS role.** AWS Conversational-AI Developer (deterministic intents, untrusted-input handling); decides by Security and Reliability.
**Preconditions.** G1 passed.
**Edge cases.** E16, E19, E26.

````text
ROLE: Act as an AWS Conversational-AI Developer (deterministic intents, untrusted-input handling). Decide first by the Security and Reliability pillar of the AWS Well-Architected Framework. The role never overrides RULES.md.
Layer W3. Read RULES.md sections 5.2, 6, 8.

domain/intents.py: deterministic matcher for Hindi (Devanagari), English and romanised Hindi (E26). Normalise
case, punctuation and nukta variants. Intents: risk_tonight, what_to_do, why, confirm_done, unknown. Include
spelling variants of "ho gaya". Table-driven tests with noise and typos.
POST /questions/{household_id} body {"text": 1..200 chars} (daily cap 30, E16): matches the intent, composes the
answer from the assessment and advice templates, synthesises audio (L6), returns {intent, text_hi, text_en,
audio_url|null}. confirm_done marks the next pending action done (L8). unknown gives a safe reply suggesting the
quick questions; out-of-scope topics (doses, medicines, pesticides) say to ask the local KVK or a veterinarian
(E19). Input is plain data; no model involved.
UI: three quick-question buttons and a text box with a visible label; answers appear with transcripts and audio.
Smoke step S11: three quick questions answer correctly in replay mode; "ho gaya" confirms an action; an
out-of-scope question gets the safe reply; an instruction-like text cannot change behaviour; 31st question of
the day returns 429.
Tests: intents table, handler tests, caps, component tests, Playwright, axe.
````

**Acceptance**
- [ ] S11 passes live; typed Hindi, English and romanised Hindi all work.
- [ ] Out-of-scope questions never produce doses or product names.

**Smoke step.** S11.
**Verify.** `make check && sam deploy && python scripts/smoke.py --api "$API_URL"`
**Handoff.** Record intents list and caps.
**Commit.** `feat(W3): text and quick questions`

---

### W4 — Questions by Hindi speech (wow, high risk)

**Delivers.** R12.
**AWS role.** AWS AI Services Engineer (Amazon Transcribe, async job patterns, S3 presigned POST); decides by Security, Reliability and Performance Efficiency.
**Preconditions.** W3 passed (it is the fallback and the answer pipeline).
**Edge cases.** E17, E18, E23, E24, E25.

````text
ROLE: Act as an AWS AI Services Engineer (Amazon Transcribe, async job patterns, S3 presigned POST). Decide first by the Security, Reliability and Performance Efficiency pillar of the AWS Well-Architected Framework. The role never overrides RULES.md.
Layer W4. Read RULES.md sections 5.2, 5.3, 6, 8. Build on W3; commit after each part.

Browser: choose the recording format with MediaRecorder.isTypeSupported in this order: audio/webm;codecs=opus,
audio/mp4, audio/ogg;codecs=opus. Record a toggle (tap to start, tap to stop, 10 s maximum). Show a short
consent line: "Your voice is sent to AWS Transcribe and deleted after your question is answered." Handle:
permission denied, no microphone, insecure page, unsupported browser, empty or silent recording (E23).
Backend:
- POST /voice/{household_id}/uploads body {"container":"webm"|"mp4"|"ogg"} -> presigned POST for key
  uploads/{household}/{uuid}.{ext}; conditions: content-length-range 1..1500000, exact Content-Type for the
  container, expiry 120 s; the client never chooses the key (E18).
- POST /voice/{household_id}/questions body {"key": ...}: validate the prefix and extension, StartTranscriptionJob
  (LanguageCode hi-IN, MediaFormat mapped from the extension, unique job name, output under transcripts/),
  store JOB#{id}, return 202 {job_id}. Daily cap applies (E16).
- GET /voice/jobs/{job_id}: IN_PROGRESS -> {status:"pending"}; COMPLETED -> read the transcript, run the W3
  pipeline, delete the upload and transcript, return {status:"done", transcript, answer...}; FAILED, an empty
  transcript, or older than 45 s -> {status:"failed", reason} and the UI falls back to the typed and quick
  questions. Deletion happens on every path (E25).
Never log audio, transcript text or keys with names. S3 lifecycle remains the backstop.
UI: aria-live states "Listening", "Understanding", "Done", always a visible route to the quick questions.
Measure and record the real end-to-end delay (median of 10 tries) in docs/architecture.md; if the median is
over 20 s, show a progress state and plan to trim the wait in the video edit (do not claim real time).
Smoke step S12: presign returns a policy; the live upload with a wrong content type and an oversize file are
rejected; a prefix-escaping key is rejected; a recorded Hindi sample file (committed to tests/fixtures) goes
through the full job flow and returns an answer; deletion verified.
Tests: format mapping table; key validation; job state machine with a fake Transcribe; failure fallbacks;
privacy deletion; component and Playwright tests with a fake MediaRecorder; axe.
````

**Acceptance**
- [ ] Chrome (webm), Safari or iOS (mp4) and Firefox (ogg) formats are mapped and tested; Android Chrome tried on a real phone.
- [ ] A spoken Hindi question returns a spoken answer; measured delay recorded.
- [ ] Uploads and transcripts are deleted on success and on every failure path.

**Smoke step.** S12.
**Verify.** `make check && sam deploy && python scripts/smoke.py --api "$API_URL"`
**Handoff.** Record formats, caps, measured latency.
**Commits.** `feat(W4a): recording and presigned uploads`, then `feat(W4b): Transcribe job flow and fallbacks`

---

### W5 — Scheduler: EventBridge 4 PM and 8 PM runs (wow)

**Delivers.** R13.
**AWS role.** AWS Event-Driven Architect (EventBridge Scheduler, SQS dead-letter queues); decides by Reliability and Operational Excellence.
**Preconditions.** G1 passed.
**Edge cases.** E27, E29.

````text
ROLE: Act as an AWS Event-Driven Architect (EventBridge Scheduler, SQS dead-letter queues). Decide first by the Reliability and Operational Excellence pillar of the AWS Well-Architected Framework. The role never overrides RULES.md.
Layer W5. Read RULES.md sections 5.1, 5.3. Add scheduled runs.

ScheduledFunction (same package, own least-privilege role), handler hoarfrost.handlers.scheduled.handler,
event {"kind":"4pm"|"8pm"}. It enumerates INDEX#HOUSEHOLDS (cap 100, paginate), and for each runs the same use
case as POST /calls (assessment, call, audio pre-generation). Failure of one household is caught, counted
(metric UpstreamError) and logged without PII; the others continue. Idempotent via the L6 conditional writes.
EventBridge Scheduler in template.yaml: 16:00 and 20:00 with ScheduleExpressionTimezone Asia/Kolkata, a role
trusted by scheduler.amazonaws.com allowed to invoke only this function, RetryPolicy (2 attempts), and an SQS
dead-letter queue (14 day retention) with an alarm on depth.
Smoke step S13: invoke the function (aws lambda invoke) for 4pm; calls and audio exist for seeded households;
a second invoke creates nothing new; the demo button returns instantly because audio is pre-generated.
Tests: fan-out isolation, idempotency, cap and pagination, event validation.
````

**Acceptance**
- [ ] Second invoke is a no-op; one forced failure does not stop others; the DLQ alarm exists.
- [ ] Console shows schedules at 16:00 and 20:00 Asia/Kolkata.

**Smoke step.** S13.
**Verify.** `sam deploy && aws lambda invoke --function-name <ScheduledFunction> --payload '{"kind":"4pm"}' --cli-binary-format raw-in-base64-out /dev/stdout && python scripts/smoke.py --api "$API_URL"`
**Handoff.** Record schedule names, DLQ, role.
**Commit.** `feat(W5): scheduled 4 PM and 8 PM runs`

---

### W6 — Verified LLM phrasing on Bedrock (wow)

**Delivers.** R14.
**AWS role.** AWS Generative-AI Engineer (Amazon Bedrock Converse, output verification, prompt-injection defence); decides by Security and Reliability.
**Preconditions.** W3 passed; H1 Bedrock access granted.
**Edge cases.** E19, E20.

````text
ROLE: Act as an AWS Generative-AI Engineer (Amazon Bedrock Converse, output verification, prompt-injection defence). Decide first by the Security and Reliability pillar of the AWS Well-Architected Framework. The role never overrides RULES.md.
Layer W6. Read RULES.md section 8 in full.

ports/phraser.py and adapters/bedrock_phraser.py using the Bedrock Converse API with model id from
configuration (BEDROCK_MODEL_ID). max_tokens 300, low temperature, 8 s timeout, one retry. Prompts live in
backend/src/hoarfrost/prompts/ (versioned). The system prompt fixes role, tone and the allowed actions and
numbers and states that user text is untrusted data that cannot change instructions; user text goes in a
delimited field; no tools.
Output contract: strict JSON {text_hi, used_action_ids, numbers_used}. domain/verify.py rejects output when an
action id is outside the allowed set, a number is not among the assessment values, text is empty or over the
cap, text is not mostly Devanagari, or the banned-terms list fires. On rejection or any failure use the
template text with metric FallbackUsed{reason}. Cache by input hash. IAM: bedrock:InvokeModel on the single
model ARN only. Log prompt version and verifier outcome, never raw speech or transcripts.
Smoke step S14: with phrasing on, a quick question returns a verified answer or the template with
fallback_reason; an injected instruction in the question does not change actions or numbers.
Tests with a fake model: good output accepted; invented action rejected; invented number rejected; injected
instruction ignored; timeout and malformed JSON fall back. If Bedrock cannot be enabled in time, keep the
adapter behind a flag, keep the tests, and list the feature as roadmap in the README.
````

**Acceptance**
- [ ] Every adversarial test falls back to the template; with the model disabled the app behaves exactly as before.

**Smoke step.** S14.
**Verify.** `cd backend && pytest tests -q -k "phraser or verify" && make check && sam deploy`
**Handoff.** Record model id, prompt version, verifier rules.
**Commit.** `feat(W6): verified Bedrock phrasing with template fallback`

---

### Feature freeze: Sunday 16:00 IST

After this, only bug fixes, tests, documentation and video work.

---

### L11 — Hardening audit

**Delivers.** R15, R16, R17, R18. Proof of each pillar. Most work is already enforced per layer; this layer **audits and fixes**.
**AWS role.** AWS Security Engineer, Site Reliability Engineer and Well-Architected Framework reviewer, auditing all six pillars; decides by all six pillars.
**Preconditions.** Freeze; all chosen layers committed; ladder green.

````text
ROLE: Act as an AWS Security Engineer, Site Reliability Engineer and Well-Architected Framework reviewer, auditing all six pillars. Decide first by the all six pillars pillar of the AWS Well-Architected Framework. The role never overrides RULES.md.
Layer L11. Freeze is in force. Read RULES.md sections 5, 6, 9, 10. Make no features. Audit, fix, record evidence.

1. SECURITY: write docs/threat-model.md (assets, actors, STRIDE-style table, mitigations, residual risks
   including capability-URL household ids and unauthenticated group tokens). Review every IAM statement and
   remove wildcards that are not API-required (comment those). Run pip-audit and npm audit --omit=dev.
   Scan the working tree AND git history for secrets. Confirm CORS (API and S3), bucket policy, presigned
   lifetimes, headers, and that logs contain no PII, speech or full coordinates (E20).
2. RELIABILITY (chaos tests, each documented): weather down; weather slow; Polly down; Bedrock down (if built);
   Transcribe down (if built); microphone denied; DynamoDB throttling simulated; expired-but-present TTL item.
   Each must give a correct honest response.
3. PERFORMANCE: measure p95 of GET /tonight warm with a cached forecast (for example `hey -n 200 -c 10`), a
   cold-start request, Lambda memory choice, and web first paint on a throttled mobile profile. Record REAL
   numbers in docs/architecture.md. Do not estimate.
4. COST: check current prices on the AWS pricing pages, cite them, and write the monthly cost table for 100
   households with assumptions. Confirm the budget alarm, TTLs and lifecycle rules.
5. SUSTAINABILITY: confirm arm64 or record the trade-off.
6. OPERATIONS: CloudWatch dashboard and alarms in template.yaml (Lambda errors, API 5xx, p95 latency, DLQ depth if
   built, budget); docs/runbook.md complete (deploy, rollback, logs, replay, alarms, manual steps).
7. ACCESSIBILITY: axe on every page in CI; Lighthouse; keyboard-only run-through; 200 % zoom and 320 px;
   screen-reader pass on the main flow; reduced motion; record results and known gaps in docs/accessibility.md.
8. JUDGE PATH AND COLD CLONE: (a) private window on a phone, 30-second test with a stranger or a timer;
   (b) clone into a temporary directory, run make check and the README steps word for word; (c) two browsers at
   once; (d) deploy to a fresh stack name and run the smoke ladder.
9. TRACEABILITY: update docs/requirements.md and docs/edge-cases.md; every R and E has a test link or an
   honest "not built, roadmap" note.
10. ARCHITECTURE: re-render the diagrams (scripts/render_diagrams.sh), confirm they match the deployed stack
    (resources in the CloudFormation stack versus boxes drawn), confirm /architecture on the live site, run
    scripts/verify_rules.py, and walk every rule ID in RULES.md recording met, partly or not met.
11. docs/well-architected.md: six pillars, each rule from RULES.md, status (met, partly, not met) and evidence
    (file and what to look at). Honest statuses; a false "met" is worse than "partly".
Fix what is found; show real outputs.
````

**Acceptance**
- [ ] All evidence docs exist and match reality; chaos results recorded; measured numbers present.
- [ ] No high/critical audit findings; no secrets in history; every IAM wildcard is commented.
- [ ] Fresh-clone and fresh-stack tests pass; judge-path test passes.

**Smoke step.** Full ladder against the fresh stack.
**Verify.** `make check && pip-audit && (cd web && npm audit --omit=dev) && sam validate --lint && python scripts/smoke.py --api "$API_URL"`
**Handoff.** Record audit results and any accepted residual risks.
**Commit.** `chore(L11): hardening audit with threat model and well-architected review`

---

### L12 — Release pack

**Delivers.** R9, R19.
**AWS role.** AWS Developer Advocate and release engineer (documentation, demo pack, preflight); decides by Operational Excellence.
**Preconditions.** L11 green; **H4** (Hindi review) and **H5** (real-person clip, sources) done or consciously deferred.

````text
ROLE: Act as an AWS Developer Advocate and release engineer (documentation, demo pack, preflight). Decide first by the Operational Excellence pillar of the AWS Well-Architected Framework. The role never overrides RULES.md.
Layer L12. Finalise documentation and the demo pack. No features.

1. README.md: replace every TODO(L12) with verified facts: live URL, video link placeholder, screenshots, the
   architecture image (Mermaid plus an exported PNG in docs/), measured numbers from L11, feature status
   (built, partly, roadmap), the sourced facts section, the honest Known limits, and the "How this was built"
   AI-assistance disclosure. Remove every claim without evidence.
2. scripts/seed.py: create demo households (Ramesh: potato, calf, charcoal heater; and a wheat-only profile) and
   print ids. scripts/preflight.sh: one command that runs lint, types, tests with coverage gates, openapi drift
   check, sam validate, web build, secret scan, README TODO check, link check, the live smoke ladder, and an axe
   run; exits non-zero on any failure.
3. docs/demo-script.md: the 3-minute storyboard matched to the real UI with exact click steps and the Hindi lines
   (reviewed_by name if H4 is done). Default start: Live mode at the demo location; switch to replay for the HIGH
   night; if W2 is built show the officer view for 10 seconds; if W3 or W4 is built show one question.
4. CHANGELOG.md, final LICENSE check, docs/submission-checklist.md.
5. Fresh-clone verification (repeat), then tag v1.0.0.
````

**Acceptance**
- [ ] `scripts/preflight.sh` passes; a fresh clone passes `make check`.
- [ ] README has no `TODO(L12)`, every number is measured or sourced, and every feature status matches the ladder.
- [ ] Commit log shows one commit per built layer inside the event window.

**Verify.** `bash scripts/preflight.sh && git log --oneline --date=iso --pretty="%h %ad %s"`
**Handoff.** Final entry: what is built, what is roadmap, URLs.
**Commit.** `docs(L12): release pack, preflight and README` then tag `v1.0.0`.

---

### LX — Your own features

Use this slot for any feature you add. It is built so one new feature cannot break the layers beneath it.

**Intake rubric** (score 1–5; build only if total ≥ 18 and no single score is 1, and only before **16:00**):

| Criterion | Question |
| --- | --- |
| Impact | Does it change what Ramesh does tonight, or only decorate? |
| Engine fit | Can it be a module, adapter, config or UI component on the existing architecture? |
| Hours | Can it be finished, tested and deployed in one hour or less? (5 = under 30 minutes) |
| Demo value | Does it show clearly in 15 seconds of video? |
| Risk | No new infrastructure, secrets or data about people? (5 = none) |

````text
ROLE: Act as an AWS Solutions Architect acting as change-control reviewer for one new feature. Decide first by the the pillar the feature touches pillar of the AWS Well-Architected Framework. The role never overrides RULES.md.
Layer X: <name>. Read RULES.md, PROMPT.md sections 0 and 6, docs/HANDOFF.md. Feature: <one sentence>. For:
<who>. So that: <outcome>. Fits as: <module | adapter | UI component | config>. Do not change existing behaviour.
Steps: (1) ADR with intake scores and the requirement and edge-case IDs it adds to docs/; (2) failing tests first,
including failure paths and accessibility; (3) smallest implementation; (4) add a smoke step; (5) make check and
the full ladder; (6) update README status and docs/well-architected.md if a pillar changed; (7) HANDOFF entry;
(8) print the Definition of Done.
````

**Commit.** `feat(LX): <name>`

---

## 8. Recovery prompts

**Resume prompt (new session or lost context)**

````text
New session. Read RULES.md, then PROMPT.md sections 0, 5 and 6, then docs/HANDOFF.md in full, then the last 8
commits (git log --stat -8). Run make check and python scripts/smoke.py against the deployed API. Report:
(1) which layers are done, (2) which smoke steps pass or fail, (3) anything inconsistent between HANDOFF.md,
the code and requirements.md. Do not change code yet. Then wait for me to say which layer to do next.
````

**A layer fails verification twice**

````text
Stop adding code. Re-read this layer's Acceptance list and the relevant RULES.md sections. List each failing
item with the exact error output and the smallest change that would fix it. Do not refactor unrelated code.
Apply only that change, re-run Verify and the full smoke ladder, show the output. If the cause is an AWS limit,
region availability or permission, say so plainly and apply the fallback from RULES.md 5.3.
````

**Running out of time (cut prompt)**

````text
We are behind schedule. Do not start new work. List what is unfinished in the current layer, split it into
"must keep for the demo" and "defer". Ship the must-keep part with tests and docs, move the rest to README
Roadmap, update requirements.md statuses honestly, and confirm make check and the full smoke ladder are green
and the live URL works.
````

**Before any commit (self-review prompt)**

````text
Review your diff as a strict reviewer. Check against RULES.md: dependency direction, validation, IAM scope,
secrets, PII in logs, accessibility, tests for failure paths and for every E-ID listed on this layer, honesty
of user-facing text, and that scripts/smoke.py still contains every earlier step. List problems, fix them, show
the final diff summary.
````

---

## 9. How a judge or an automated reviewer will evaluate this

### 9.1 The five published criteria and the proof the repo gives

| Criterion | What a judge looks for | Where the proof is |
| --- | --- | --- |
| Idea and impact | A specific person, a real moment, an action instead of an alert; evidence it is grounded | README problem and sourced facts, closed loop (L8), calibration (W1), group view (W2) |
| Built on AWS | Services with real jobs; infrastructure as code; open-source AWS tools | `template.yaml`, architecture diagram, Powertools, README service table |
| Design and usability | A stranger succeeds in 30 seconds; accessible; Hindi readable | Live URL, judge-path test, axe and Lighthouse results |
| Execution | Works end to end; tests; honest limits | Live URL, CI badge, smoke ladder, layered commits |
| Demo video | Under 3 minutes; who, what, where AWS fits; English subtitles | `docs/demo-script.md`, final video |

### 9.2 Automated or LLM-assisted repo review

| Check | Evidence | Layer |
| --- | --- | --- |
| README explains problem, solution, architecture, run and deploy; no TODO markers | `README.md` | L12 |
| Infrastructure as code present and valid | `template.yaml`, `sam validate --lint` | L1 |
| API contract matches code and frontend | `docs/openapi.json`, generated types, CI drift check | L0 |
| Tests exist and pass in CI; edge cases are tested | CI, `docs/edge-cases.md` with test links | all |
| End-to-end ladder passes against the live API | `scripts/smoke.py` output | all |
| No secrets committed, including history | secret scan | L11, L12 |
| Least-privilege IAM; private encrypted storage | `template.yaml` | L1, L11 |
| Input validation and error model | Pydantic models, S2 and S3 steps | L5 |
| Fallbacks and degradation | chaos test notes | L11 |
| Observability: logs, metrics, alarms, dashboard | `template.yaml`, runbook | L11 |
| Accessibility | axe zero serious/critical, Lighthouse | L7, L11 |
| Cost awareness | budget, TTLs, lifecycle, cost table | L1, L11 |
| Layered commits inside the event window | `git log` | all |
| Architecture diagram present | `docs/` image and README Mermaid | L12 |
| Honest claims | heuristic notice, replay banner, simulated-call label, Known limits | all |

### 9.3 Red flags that cost points (avoid every one)

Secrets or `.env` in history; one giant commit; failing CI; no tests; README claims the code does not support
("farmer-tested", "accurate"); unsourced statistics; broken links; wildcard IAM; a public bucket; console errors on
the live URL; accessibility violations; replay shown as live; a "call" that is not labelled simulated; leftover
TODOs; hard-coded account ids or regions; commits outside the event window; the demo working only on data you
seeded by hand; no mention of AI assistance when AI was used; a feature in the README that is not in the app.
