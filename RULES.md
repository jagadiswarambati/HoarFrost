# RULES.md — Hoarfrost engineering rules (v3)

> Every human and every AI coding agent MUST read this file first.
> **Precedence:** this file beats `PROMPT.md`. Explicit owner decisions **D1–D6** in `PROMPT_POLISH.md` section 1 (Analytics tab, finite slideshow / remove "How it works", demo-only `/signup/` & `/login/` storing only `{name, signedInAt}`, dual dark/light themes, anti-slop rules, dynamic left sidebar) override `PROMPT_FRONTEND.md` and `P-3` solely for those mock session routes (no real auth/Cognito added). If a rule is impossible, write an ADR in `docs/adr/`; never break it silently.
> **Keywords:** MUST = the layer is not done without it. SHOULD = do it unless an ADR says why not. NEVER = forbidden.
> **Every rule has an ID and a "Verified by" column.** A rule with no check is a wish. `scripts/verify_rules.py` (created in L0, extended per layer) runs the automatic checks; the rest are checked by hand in L11 and recorded in `docs/well-architected.md`.

The project has five root documents: `README.md` (judge-facing), `PROMPT.md` (layered build prompts), `RULES.md` (this file), `ARCHITECTURE.md` (diagrams and decisions), `DEPLOY.md` (every deployment command and the deploy checkpoints). **Changing structure, a route, a table key or a service means updating `ARCHITECTURE.md` in the same commit (RULE A-4).**

---

## 1. Honesty and product claims

| ID | Rule | Verified by |
| --- | --- | --- |
| H-1 | NEVER claim crops were saved, farmers tested it, or accuracy, unless evidence is in the repo. Use "designed for" and "heuristic". | README grep for banned claims in `preflight.sh`; manual read in L12 |
| H-2 | The frost model is a transparent rule-based heuristic. README, UI and code comments MUST say so. | UI test finds the notice on `/` and `/tonight`; README check |
| H-3 | Replay data MUST be labelled on screen and in the API (`data_source: "replay"`) every time it is shown. NEVER pass replay as live. | Handler test; Playwright asserts badge text |
| H-4 | The 4 PM alert is a **simulated call inside the web app**. Say so wherever it appears. NEVER imply real telephony or SMS. | Playwright asserts the notice; README check |
| H-5 | NEVER give pesticide, fertiliser, medicine or veterinary **dose** advice. Out-of-scope questions get "ask your local KVK or veterinarian". | Intent tests; verifier banned-term test |
| H-6 | All advice text comes from `backend/config/advice.json`. An LLM may rephrase it; it MUST NOT add actions, numbers or times. **No action may be added without a cited source** (the earlier "smoke upwind" action was removed because the FAO manual does not support it). | Schema test: every action has `source`; verifier tests |
| H-7 | `thresholds.json` carries `reviewed` and `source` fields; README lists what is unreviewed. | Schema test; README check |
| H-8 | Hindi copy MUST be reviewed by a fluent speaker before the video (`reviewed_by` in `advice.json`), or the README says it is unreviewed. | `preflight.sh` warns if empty |
| H-9 | Position honestly: IMD already issues regional frost and cold-wave warnings. Hoarfrost complements them with household-specific, explained, voice-first, closed-loop delivery and is **not benchmarked** against IMD. | README text check |
| H-10 | NEVER fabricate statistics, sources, testimonials or benchmark numbers. Every number in README or video has a link or a measurement file. | Link check; L12 review |

---

## 2. Scope and process

| ID | Rule | Verified by |
| --- | --- | --- |
| P-1 | Build **one layer at a time**, in `PROMPT.md` order. NEVER build a future layer early. | `docs/HANDOFF.md` has one entry per layer; commit log |
| P-2 | **Feature freeze: Sunday 20 Dec 2026, 16:00 IST.** After it: bug fixes, docs, tests, demo polish only. | Commit timestamps vs freeze (preflight) |
| P-3 | Hard cut list: login or Cognito, real telephony or SMS, languages beyond Hindi (voice) and English (labels), native app, payments, model training, maps. | Code review |
| P-4 | New features go through the LX intake rubric (score at least 18, no 1, before 16:00) and fit the architecture without bending it. | ADR with scores |
| P-5 | One Conventional Commit per layer at minimum (`feat(L4): ...`). NEVER squash layer commits away. NEVER backdate: every commit MUST fall inside 17 Dec 2026 08:00 IST to 20 Dec 2026 23:59 IST. | `git log --date=iso` check in preflight |
| P-6 | `main` MUST stay green. CI runs ruff, mypy, pytest with coverage gates, OpenAPI drift check, `sam validate --lint`, web lint, typecheck, tests, axe. | CI status |
| P-7 | Contracts first: `docs/contracts.md` and `docs/openapi.json` are the source of truth; TypeScript types are generated from them; CI fails on drift. | `make check` diff test |
| P-8 | Every layer ends with a smoke-ladder step, a `docs/HANDOFF.md` entry and a commit. Later layers never weaken earlier smoke steps. | `scripts/smoke.py` output |
| P-9 | Requirements (R-IDs) and edge cases (E-IDs) from `PROMPT.md` are tracked in `docs/requirements.md` and `docs/edge-cases.md`; each has a test link or an honest "not built, roadmap". | L11 traceability audit |
| P-10 | If an AI coding agent is used, the README says so in "How this was built". The event Rules page (`wemakedevs.org/aws/winter/rules`) MUST be read for AI-tool and originality policy before submission. | README section; checklist in L12 |

---

## 3. Architecture (ARCHITECTURE.md is the picture; these are the rules)

| ID | Rule | Verified by |
| --- | --- | --- |
| A-1 | **Hexagonal.** `domain/` is pure: no `boto3`, no HTTP client, no clock or randomness except through ports. Dependencies point inward only. | `tests/unit/test_architecture.py` scans imports |
| A-2 | Handlers are thin (about 60 lines): parse, validate, call domain, format. Logic lives in `domain/`. | Code review; test |
| A-3 | **One Lambda codebase**, at most two functions (`ApiFunction`, `ScheduledFunction`), each with its own least-privilege role. Diagrams show them as one box; `ARCHITECTURE.md` says so. | `template.yaml` review |
| A-4 | `ARCHITECTURE.md` and the in-app `/architecture` page match the deployed system. Any structural change updates both in the same commit. | `scripts/verify_rules.py` compares route list and service list in `ARCHITECTURE.md` with `docs/openapi.json` and `template.yaml` |
| A-5 | **Single DynamoDB table** `hoarfrost`, on-demand, TTL attribute `ttl`. Key design is in `ARCHITECTURE.md` section 6 and enforced by tests. | Store tests |
| A-6 | Frontend is a **static export** (`output: 'export'`) that talks only to the HTTP API. No SSR. | `next.config` check; build output |
| A-7 | Region is a parameter. Use `ap-south-1` only if Polly Kajal (hi-IN, neural), Transcribe `hi-IN` and the chosen Bedrock model are all available there. Record the decision in `docs/adr/0001-region.md`. (Polly neural voices are documented as available in ap-south-1; check Transcribe and Bedrock in the console.) | ADR exists |
| A-8 | Code layout is exactly the tree in `PROMPT.md` L0 and `ARCHITECTURE.md` section 2: `domain/`, `ports/`, `adapters/`, `i18n/`, `handlers/`, `prompts/`, `config/`. | `verify_rules.py` checks directories |

---

## 4. Code quality

| ID | Rule | Verified by |
| --- | --- | --- |
| Q-1 | Python 3.12, type hints everywhere. `mypy --strict` MUST pass on `domain/` and `ports/`; plain mypy elsewhere. | `make type` |
| Q-2 | `ruff check` and `ruff format --check` pass, line length 100. | `make lint` |
| Q-3 | Pydantic v2 models (frozen where possible) for every request, response and stored item. | Contract tests |
| Q-4 | Pure functions for logic; no module-level mutable state; no `print` (use the logger). | Ruff rule T20 |
| Q-5 | Typed domain errors (`ValidationError`, `NotFound`, `UpstreamUnavailable`); handlers translate them to the error model (section 8). | Handler tests |
| Q-6 | Coverage at least 90 % on `domain/`, at least 80 % overall. Tests NEVER use the network or real AWS (fakes, `moto` or botocore stubber). | `pytest --cov-fail-under`; no-network fixture |
| Q-7 | `hypothesis` property tests for the risk engine: ground temperature never above 2 m temperature; more cloud never lowers it; more wind never lowers it; deterministic; level monotone in threshold. | Test file exists and passes |
| Q-8 | TypeScript `strict: true`; ESLint (`next/core-web-vitals` plus `jsx-a11y`); Prettier; no `any` without a comment. | `npm run lint && npm run typecheck` |
| Q-9 | Web tests: Vitest and Testing Library for components; Playwright with `@axe-core/playwright` for flows. | CI |
| Q-10 | Initial JS at most 150 KB gzip (the `/architecture` page is a separate route and may load its SVGs lazily). | Size check in CI |
| Q-11 | No dead code, no commented-out code, no TODO in `main` at submission except those listed in README "Known limits". Dependencies are pinned, minimal and justified in the commit body. | Grep in preflight |
| Q-12 | Docstrings on public functions state units (°C, m/s, %, IST). | Review |

---

## 5. AWS Well-Architected: six pillars

Evidence for every row is recorded (file and what to look at, status met, partly or not met) in `docs/well-architected.md` during L11. A false "met" is worse than "partly".

### 5.1 Operational excellence

| ID | Rule | Verified by |
| --- | --- | --- |
| O-1 | All infrastructure is code in `template.yaml` (AWS SAM); the Amplify app is created by `scripts/deploy.sh init`. The only console steps are creating the IAM deploy user, the Anthropic first-time-use form if W6 uses an Anthropic model, and Builder Center tasks, all listed in `docs/runbook.md`. | Runbook; stack deploys from clean clone |
| O-2 | `./scripts/deploy.sh all` works from a fresh clone and a fresh stack name (`make deploy` calls it). | Cold-clone test in L11 (DEPLOY.md section 13) |
| O-7 | **Deploy from the terminal only, at the checkpoints in `DEPLOY.md` section 5.** No `sam deploy --guided`, no GitHub-to-Amplify connection, no hand-made resources. `AllowedOrigin` is the real Amplify URL, never `*`. CI checks code but never deploys. `.deploy.env`, keys and `site.zip` are git-ignored. | `verify_rules.py` checks `.gitignore` and that `scripts/deploy.sh` exists; `./scripts/deploy.sh verify` after every deploy |
| O-3 | Structured JSON logs with AWS Lambda Powertools Logger; every line has `request_id`; household references are hashed. Log retention 14 days. | Log sample in L11 |
| O-4 | Powertools Metrics: `AssessmentsRun`, `CallsGenerated`, `ActionsConfirmed`, `FallbackUsed{reason}`, `UpstreamError{service}`. Tracing active (X-Ray). | Console check; unit test on emitter |
| O-5 | Alarms (Lambda errors, API 5xx, p95 latency, DLQ depth if W5, budget) and a CloudWatch dashboard, defined in `template.yaml`. | `sam validate`; console |
| O-6 | `docs/runbook.md`: deploy, roll back, read logs, switch replay, what each alarm means, manual steps. `scripts/preflight.sh` runs before every submission. | File exists; preflight green |

### 5.2 Security

| ID | Rule | Verified by |
| --- | --- | --- |
| S-1 | **Least-privilege IAM.** Each statement names actions and resource ARNs. NEVER `Action: "*"`. `Resource: "*"` only where the API requires it (for example `polly:SynthesizeSpeech`, `transcribe:StartTranscriptionJob`) with a comment on the line. | `verify_rules.py` scans `template.yaml` |
| S-2 | No secrets in the repo, logs, bundle or URLs. Configuration is environment variables or SSM parameters. | Secret scan on tree and history |
| S-3 | S3: Block Public Access on, SSE on, bucket policy denies non-TLS, objects reachable only by presigned URLs (reads at most 15 min, uploads at most 2 min), CORS limited to the Amplify origin and localhost. | `template.yaml` test; live CORS check |
| S-4 | Uploads use **presigned POST** with `content-length-range` 1 B to 1.5 MB, content type limited to `audio/webm`, `audio/mp4`, `audio/ogg`, fixed prefix `uploads/{household}/`, UUID keys. | Handler test |
| S-5 | Store object **keys**, never presigned URLs; sign on read. | Store test |
| S-6 | Validate **every** input with Pydantic (type, range, length, enum); reject unknown fields; JSON body at most 256 KB; coordinates inside lat 6 to 38 and lon 68 to 98. | Property tests; handler tests |
| S-7 | API Gateway CORS allows only the Amplify origin and `http://localhost:3000`; stage throttling on; no wildcard origin. | Live `curl -H Origin` check |
| S-8 | **Data minimisation:** store first name, language, coarse location (rounded to 2 decimals), crops, animals. NEVER store phone numbers, exact addresses, or recordings after processing (delete uploads and transcripts after use; S3 lifecycle is the 1-day backstop). | Store schema test; lifecycle in template |
| S-9 | Household ids are random UUID4 capability tokens (no login). This is a **documented residual risk** in `docs/threat-model.md` with mitigations. Households expire after 14 days. Daily caps per household: 50 calls and 30 questions. | Threat model; cap tests |
| S-10 | `pip-audit` and `npm audit --omit=dev` show no high or critical issues at submission. | Preflight |
| S-11 | Web security headers set on the Amplify app by `scripts/deploy.sh web` (manual deployments do not read `amplify.yml`): `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy` (`microphone=(self)`), and a CSP. A Next.js static export needs inline bootstrap scripts, so the CSP starts in **Report-Only**; tighten with hashes or record an ADR for any remaining `unsafe-inline`. No `dangerouslySetInnerHTML`. | Header check with `curl -I`; ADR |
| S-12 | LLM and untrusted-text rules are in section 9. | Section 9 checks |
| S-13 | Polly receives plain text (`TextType=text`), never SSML built from user input. | Adapter test |

### 5.3 Reliability

| ID | Rule | Verified by |
| --- | --- | --- |
| R-1 | Every outbound call has a timeout (weather 3 s, Polly 5 s, Bedrock 8 s) and at most 2 retries with exponential backoff and jitter. Lambda timeout 15 s. | Adapter tests with fake clock |
| R-2 | **Graceful degradation** (table below) is a requirement. | Chaos tests in L11 |
| R-3 | Writes are idempotent: conditional writes keyed by household, date and kind. A retried invocation MUST NOT create duplicates. | Store tests |
| R-4 | Scheduler failures go to an SQS dead-letter queue with an alarm; one household's failure MUST NOT stop the others. Schedules have a retry policy and an explicit time zone `Asia/Kolkata`. | Template review; W5 test |
| R-5 | **TTL lag:** DynamoDB deletes expired items later (typically within days; AWS says it is best effort). Every read MUST check `ttl` against the clock itself. | Store test with expired-but-present item |
| R-6 | Do not set reserved concurrency without checking account quotas; throttle at API Gateway instead. | Template review |
| R-7 | The risk engine returns `INSUFFICIENT_DATA` rather than guessing when fewer than 6 usable hours of the 9-hour night window exist. | Unit tests |

| Dependency fails | Behaviour |
| --- | --- |
| Open-Meteo | Use cached forecast (at most 12 h old), mark `data_source: "cache"` with a visible notice; if none, return `INSUFFICIENT_DATA` and say so |
| Polly | Return text and transcript with `audio_status: "unavailable"` |
| Bedrock | Use the Hindi template; emit `FallbackUsed{reason=llm}` |
| Transcribe | Show quick-question buttons and typed input |
| Microphone denied or unsupported | Same quick-question path |

### 5.4 Performance efficiency

| ID | Rule | Verified by |
| --- | --- | --- |
| F-1 | Audio is pre-generated and cached by content hash so the demo play is instant. | Handler test; timing |
| F-2 | `GET /tonight/{id}` p95 at most 500 ms warm with a cached forecast; first paint at most 2.5 s on a throttled mobile profile. **Record measured numbers**, never estimates. | `docs/architecture.md` figures from L11 |
| F-3 | Lambda memory chosen by measurement (start 512 MB); result recorded. | L11 note |
| F-4 | Transcribe is asynchronous (start job, poll up to 45 s) so no request blocks near the HTTP API 30 s integration limit. | W4 test |
| F-5 | Static front end, no client fetch waterfall longer than two requests. | Playwright network check |

### 5.5 Cost optimisation

| ID | Rule | Verified by |
| --- | --- | --- |
| C-1 | DynamoDB on-demand with TTL; S3 lifecycle (uploads and transcripts 1 day, audio 7 days); log retention 14 days. | `template.yaml` |
| C-2 | Polly output cached by content hash; Bedrock `max_tokens` at most 300 and cached by input hash. | Adapter tests |
| C-3 | AWS Budget alarm (default USD 5 a month, parameterised) in `template.yaml`. | Stack output |
| C-4 | `docs/architecture.md` has a monthly cost table for 100 households with assumptions. Prices MUST come from the AWS pricing pages at the time, never from memory. | L11 review |

### 5.6 Sustainability

| ID | Rule | Verified by |
| --- | --- | --- |
| U-1 | Prefer arm64 (Graviton) Lambda built with `sam build --use-container`. If Docker is unavailable use `x86_64` and record the trade-off. | ADR |
| U-2 | Serverless and scale-to-zero; no always-on compute; single region; no cross-region replication. | `template.yaml` |
| U-3 | Cache forecasts and audio; expire data not needed; one Devanagari font subset, no large media. | Bundle report |

---

## 6. Accessibility (WCAG 2.2 AA plus low-bandwidth and low-literacy needs)

| ID | Rule | Verified by |
| --- | --- | --- |
| X-1 | Every audio has a visible transcript in Hindi and English beside the player. | Playwright |
| X-2 | `lang="hi"` on Hindi text, `lang="en"` on English; Noto Sans Devanagari with fallback. | Component tests |
| X-3 | Contrast at least 4.5:1 for text and 3:1 for UI components. Risk is shown as text **and** icon, never colour alone. | axe; review |
| X-4 | Fully keyboard operable, visible focus, logical order, skip link. Record control is a **toggle** (tap to start, tap to stop), not press-and-hold. | Keyboard-only run-through |
| X-5 | Touch targets at least 44 by 44 CSS px; works at 200 % zoom and 320 px width without horizontal scroll. | Playwright viewport tests |
| X-6 | Status changes use `aria-live="polite"`; errors are plain language, say what happened and what to do. | Component tests |
| X-7 | Respect `prefers-reduced-motion`; no autoplay audio. | Test |
| X-8 | The `/architecture` page gives each diagram a text alternative (a numbered description) so it is not image-only. | axe; test |
| X-9 | Gate: zero serious or critical axe violations on every page in CI; Lighthouse accessibility at least 95; one keyboard-only and one screen-reader pass recorded in `docs/accessibility.md`. | CI; doc |

---

## 7. Documentation

| ID | Rule | Verified by |
| --- | --- | --- |
| D-1 | The five root documents exist and agree: `README.md`, `PROMPT.md`, `RULES.md`, `ARCHITECTURE.md`, `DEPLOY.md`. | `verify_rules.py` |
| D-2 | `ARCHITECTURE.md` diagrams are valid Mermaid (`mmdc` renders all of them) and are exported to `web/public/architecture/*.svg`. | `scripts/render_diagrams.sh` in preflight |
| D-3 | README has no `TODO(L12)` at submission and every feature status matches the smoke ladder. | Preflight grep |
| D-4 | `docs/` contains: contracts, openapi.json, requirements, edge-cases, HANDOFF, runbook, well-architected, threat-model, accessibility, demo-script, ADRs. | File check |

---

## 8. API conventions

- JSON only. Paths are those in `README.md` and `docs/openapi.json`.
- **Error model** for every non-2xx: `{"error": {"code": "string", "message": "string", "request_id": "string"}}`. Stable codes: `invalid_input`, `not_found`, `upstream_unavailable`, `rate_limited`, `internal`. No stack traces or internal names leak. (Verified by handler tests.)
- Status codes: 200/201 success, 202 accepted (async), 400 invalid, 404 not found, 409 conflict, 429 throttled, 502/503 upstream, 500 unexpected.
- Every assessment response includes `data_source` (`live`, `cache` or `replay`), `generated_at`, `model_version` of the rules, and the inputs snapshot used.
- Timestamps are ISO 8601 with offset; user-facing times in IST. "Tonight" semantics: the night window is 22:00 to 07:00 IST and before 07:00 the anchor date is yesterday (`docs/contracts.md`).

---

## 9. AI and LLM rules

| ID | Rule | Verified by |
| --- | --- | --- |
| L-1 | The risk engine and action list are deterministic code. The LLM is a phraser and answerer, never the decision-maker, and has **no tools**. | Architecture test |
| L-2 | LLM output MUST be strict JSON `{"text_hi", "used_action_ids", "numbers_used"}`. A verifier rejects it (falling back to the template) if an action id is outside the allowed set, a number is outside the assessment's values, text is empty or too long or not mostly Devanagari, or a banned-term check (doses, pesticide names) fires. | Verifier tests with adversarial outputs |
| L-3 | User questions and transcripts are **untrusted data**, passed in a delimited field; the system prompt states they cannot change instructions. Intents such as "done" use deterministic keyword matching, not the model. | Injection tests |
| L-4 | Prompts live in `backend/src/hoarfrost/prompts/` as versioned files and are tested with a fake model. | Test |
| L-5 | Log prompt version and verifier outcome; never raw speech. | Log test |
| L-6 | Bedrock access is scoped to one model ARN from configuration. | `template.yaml` |
| L-7 | **Agent prompts (`PROMPT.md`) each open with an AWS role** (for example Solutions Architect, Security Engineer, SRE) so the agent applies that discipline; the role never overrides this file. | `verify_rules.py` checks every layer has a `ROLE:` line |

---

## 10. Definition of Done (every layer)

- [ ] Acceptance criteria in `PROMPT.md` for the layer are met.
- [ ] `make check` passes (ruff, mypy, pytest with coverage gates, web lint, typecheck, tests, OpenAPI drift).
- [ ] `python scripts/verify_rules.py` passes.
- [ ] `sam validate --lint` passes; if the layer's **Deploy** line says so, `./scripts/deploy.sh backend` and/or `web` succeeded and `./scripts/deploy.sh verify` is green.
- [ ] Tests cover failure paths, not only the happy path; each listed E-ID has a test.
- [ ] The layer's pillar checklist was walked; exceptions are in an ADR.
- [ ] No new secret, wildcard IAM, public bucket or unvalidated input.
- [ ] `ARCHITECTURE.md` updated if structure changed; README updated if behaviour changed.
- [ ] Smoke ladder step added and green; `docs/HANDOFF.md` entry appended.
- [ ] One Conventional Commit made.

**Test pyramid:** many domain unit tests, a moderate number of handler tests (fakes or moto), a few contract tests (recorded fixtures), a small number of Playwright flows plus an axe scan.

---

## 11. Forbidden list

NEVER: commit credentials, keys, `.env`, `.aws-sam/`, `node_modules/`; use `Action: "*"`; make a bucket public; log voice content, transcripts or full coordinates; call real AWS or the internet from unit tests; skip a failing test; disable lint or type rules to pass CI without an ADR; hard-code an account id or region; present replay as live; fabricate statistics, sources, testimonials or benchmark numbers; claim a standard (WCAG, Well-Architected) beyond what was checked and recorded; add a feature after the freeze; edit generated OpenAPI or type files by hand.

---

## 12. Hackathon compliance checklist

- [ ] Student verification shows "verified" on AWS Builder Center.
- [ ] Built on AWS open-source tools and/or services (Lambda, API Gateway, DynamoDB, S3, EventBridge Scheduler, Transcribe, Polly, Bedrock, Amplify, Powertools).
- [ ] Repo, writeup and a demo video **under 3 minutes** ready; submit before **midnight IST Sunday 20 Dec 2026** (target 22:00).
- [ ] Event Rules page read for AI-tool and originality policy; README discloses AI assistance.
- [ ] Two sourced statistics with links appear in the writeup; no unsourced numbers anywhere.

---

## 13. Facts these rules rest on (checked against AWS documentation on 20 Dec 2026)

| Fact | Source |
| --- | --- |
| Polly neural voices are listed for ap-south-1 (Mumbai) among other regions; Kajal is the neural hi-IN voice | [Polly neural voices](https://docs.aws.amazon.com/polly/latest/dg/NTTS-main.html), [launch note](https://aws.amazon.com/about-aws/whats-new/2022/07/amazon-polly-neural-tts-support-hindi-indian-english) |
| DynamoDB TTL deletes expired items typically within a few days; expired items still appear in reads and should be filtered | [DynamoDB TTL](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/TTL.html) |
| HTTP API maximum integration timeout is 30 s and not adjustable | [HTTP API quotas](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-quotas.html) |
| EventBridge Scheduler supports cron in a chosen time zone, retry policies and a dead-letter queue | [Schedule types](https://docs.aws.amazon.com/scheduler/latest/UserGuide/schedule-types.html) |
| Powertools `APIGatewayHttpResolver` takes `enable_validation` and generates OpenAPI from type annotations | [Powertools OpenAPI](https://docs.aws.amazon.com/powertools/python/latest/core/event_handler/openapi/) |
| Amplify manual deployments (no Git) work for static sites, via `create-deployment`, a zip upload and `start-deployment` | [Manual deploys](https://docs.aws.amazon.com/amplify/hosting/userguide/manual-deploys.md), [create-deployment](https://docs.aws.amazon.com/cli/latest/reference/amplify/create-deployment.html) |
| Amplify custom headers can be set with `update-app --custom-headers` | [update-app](https://docs.aws.amazon.com/cli/latest/reference/amplify/update-app.html) |
| Bedrock serverless models are auto-enabled; Anthropic models still need a first-time-use form | [Model access](https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html) |

Re-check any fact you rely on that is not in this table; NEVER invent AWS parameters, IAM actions, quotas or prices.

## Frontend extension

Frontend work after L10 and A1 follows `PROMPT_FRONTEND.md` (layers F0 to F10). Its rules FR-1 to FR-14 (photo credits, slideshow motion safety, opaque text containers, untrusted model output, no localhost probing before a click, optional login, bundle budgets) extend this file and are verified by `scripts/verify_rules.py` and the F10 audit. This file wins on any conflict.