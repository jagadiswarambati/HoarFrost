# HANDOFF.md — Hoarfrost layer handoff log

> Each completed layer appends one entry below describing what now exists, exposed interfaces, decisions made, and open issues. A fresh agent or developer session reads this file right after `RULES.md` and `ARCHITECTURE.md` to resume cleanly without losing context.

---

## Entries

### L0 — Foundation and contracts (2026-12-20)

- **Role:** AWS Solutions Architect (contract-first design; Operational Excellence & Reliability).
- **What now exists:**
  - Four root documents: `README.md`, `PROMPT.md`, `RULES.md`, `ARCHITECTURE.md` (status banner notes L0 foundation; diagrams unchanged).
  - Root scaffolding: `LICENSE` (MIT), `.gitignore`, `.editorconfig`, `.env.example` (names only), `Makefile`, `.github/workflows/ci.yml`.
  - Backend package layout under `backend/src/hoarfrost/`: `domain/`, `ports/`, `adapters/`, `i18n/`, `handlers/`, `prompts/`, `config/`, plus `backend/config/`.
  - `backend/pyproject.toml`: pinned deps (`aws-lambda-powertools==3.42.1`, `pydantic==2.14.4`; dev: `ruff==0.17.8`, `mypy==2.5.0`, `pytest==9.2.0`, `pytest-cov==7.1.0`, `hypothesis==6.177.1`, `moto==5.2.7`, `pip-audit==2.10.1`, `jsonschema==4.26.0`), ruff line length 100 (`T20` no-print on backend), mypy strict on `domain` & `ports`, pytest coverage gate `--cov-fail-under=80`.
  - `backend/src/hoarfrost/handlers/api.py`: `APIGatewayHttpResolver(enable_validation=True)` with only `GET /health` returning `{"status":"ok","version":"0.1.0"}` plus RULES.md §8 error-model handlers for 404/500.
  - `scripts/export_openapi.py` -> generates deterministic `docs/openapi.json` (OpenAPI 3.1.0) from Powertools resolver.
  - `web/`: Next.js `16.5.3` static export (`output: "export"`), React `19.3.1`, TypeScript `5.9.3` (`strict: true`, `typeRoots: ["./node_modules/@types"]`), ESLint `9.39.5` (`eslint-config-next/core-web-vitals` + full `jsx-a11y` recommended + `react/no-danger`), Prettier `3.10.3`, Vitest `5.1.2`, `openapi-typescript` `7.13.0` (`web/src/api/schema.d.ts`), honest placeholder page + test.
  - `scripts/verify_rules.py`: automated checks for D-1 (root docs), A-8 (layout), A-1 (`domain/` import purity), S-1 (IAM wildcard scan, skips until `template.yaml` in L1), L-7 (`ROLE:` in every PROMPT.md layer), H-1 (banned README claims), P-5 (commit timestamps inside 17 Dec 08:00 to 20 Dec 23:59 IST).
  - `scripts/smoke.py`: smoke ladder with `--api`, `--only`, `--skip-live`, stub step `S0` ("ladder runs").
  - Docs: `docs/requirements.md`, `docs/edge-cases.md`, `docs/contracts.md` (single source of truth), `docs/adr/0000-template.md`, `docs/adr/0002-architecture.md`, `docs/adr/0003-local-python-version.md`.
- **Tool versions recorded:** Python `3.13.7` (local; ADR-0003 targets Python 3.12 in CI/Lambda), Node `v24.19.0`, npm `12.0.2`, GNU Make `4.4.1` (installed via winget `ezwinports.make`), AWS CLI `2.40.3`, SAM CLI `1.172.1`, Docker `29.6.2`, git `2.54.0.windows.1`, uv `0.11.28`.
- **Region placeholder:** Not yet selected. Pending Human Gate **H1** (`docs/adr/0001-region.md`) before Layer 1.
- **How contracts are generated:** `make openapi` runs `scripts/export_openapi.py` (writes `docs/openapi.json` from Powertools resolver) then `npm --prefix web run gen:api` (writes `web/src/api/schema.d.ts` via `openapi-typescript`). `make check` enforces `git diff --exit-code docs/openapi.json web/src/api/schema.d.ts`.
- **Open items before L1:**
  - Product owner confirmation of H0 (AWS IAM admin credentials, billing alert, Builder Center student verification, event Rules page read).
  - Human Gate H1: verify Polly Kajal (hi-IN neural), Transcribe hi-IN, and Bedrock model availability in chosen region; commit `docs/adr/0001-region.md`.
  - Restart terminal or ensure `ezwinports.make` bin directory is on `PATH` to invoke bare `make`.

### L2 — Domain: time semantics and the frost risk engine (2026-12-20)

- **Role:** AWS Serverless Developer (pure testable domain code; Reliability & Operational Excellence).
- **Precondition note:** L1 live smoke ladder passed (`S0`, `S1`, `S1b` green on `https://sew7frfom2.execute-api.ap-south-1.amazonaws.com/prod`).
- **What now exists:**
  - `backend/src/hoarfrost/ports/clock.py`: `Clock(Protocol)` with `now(self) -> datetime`.
  - `backend/config/thresholds.json`: `params_version`, `reviewed: false`, `source: "TODO"`, `crop_thresholds_c` (`sensitive: 1.0`, `moderate: 0.0`, `hardy: -2.0`), `rad_coeff_a_c: 3.0`, `wind_scale_b_ms: 4.0`, `watch_margin_c: 1.5`, `uncertainty_band_c: 1.0`, `warm_night_offset_c: 6.0`, `min_usable_hours: 6`, `low_lying_adjust_c: 1.0`, `calf_trigger_c: 7.0`, `heater_trigger_c: 10.0`.
  - `backend/src/hoarfrost/domain/models.py`: frozen Pydantic v2 models `RiskLevel`, `CropClass`, `FieldPosition`, `HourlyPoint` (aware time + E4 range checks, rejects NaN/inf), `CropAssessment`, `Assessment` (includes `cold_risk`, `frost_module_active`, `per_crop`, `inputs`, `rules_version`, `params_version`).
  - `backend/src/hoarfrost/domain/timeutil.py`: `ensure_aware(dt)`, `to_ist(dt)`, `night_anchor_date(now)`, `night_anchor_from_clock(clock)`, `night_window(anchor)`, `in_night_window(dt, window_start, window_end)` in `Asia/Kolkata`.
  - `backend/src/hoarfrost/domain/config.py`: `ThresholdsConfig`, `load_thresholds(path: Path | None = None) -> ThresholdsConfig`.
  - `backend/src/hoarfrost/domain/risk.py`: `RULES_VERSION = "1.0.0"`, `MAX_SITE_ADJUST_C = 2.0`, `radiative_cooling_c(cloud_cover_pct, wind_ms, *, coeff_a_c, wind_scale_b_ms) -> float`, `estimate_ground_temp_c(temp_2m_c, cloud_cover_pct, wind_ms, *, coeff_a_c, wind_scale_b_ms, site_adjust_c=0.0) -> float`, `classify_level(t_ground_c, threshold_c, *, watch_margin_c=1.5) -> RiskLevel`, `assess_night(points, *, anchor_date, crops, config, field_position=FieldPosition.FLAT) -> Assessment`.
  - Tests: `backend/tests/unit/test_timeutil.py`, `test_config.py`, `test_risk.py` (including Hypothesis properties for `t_ground <= t_2m`, cloud monotonicity, wind monotonicity, determinism, and level monotonicity in threshold).
- **Rounding policy:** All comparisons use unrounded floats; rounding occurs only at display (1 dp) or spoken Hindi (`numbers_hi.py` in L3).
- **Verification:** 53 pytest tests passing, `domain/` coverage 99%+ (`TOTAL` 95.70%), `mypy --strict` clean on `domain/` and `ports/`, `make check` green, `smoke.py --skip-live` green.
- **Note:** Pre-existing uncommitted L1 files remain unstaged in the working tree; L2 commits only L2 files.

### L3 — Domain: advice and Hindi call copy (2026-12-20)

- **Role:** AWS Serverless Developer (localisation & accessibility focus; Reliability & Operational Excellence).
- **What now exists:**
  - `backend/config/advice.json`: `version: "1.0.0"`, `reviewed_by: null`, 3 cited FAO-sourced frost actions (`frost_light_irrigation`, `frost_cover_seedlings`, `frost_prepare_covers`). No smoke/burning advice. Schema supports `module` in `{"frost", "livestock", "heater"}` for L10.
  - `backend/config/banned_terms.json`: Hindi and English banned terms (doses, pesticides, fertilisers, medicines, smoke/burning).
  - `backend/src/hoarfrost/domain/numbers_hi.py`: `round_temp_for_speech(temp_c)` (half away from zero) and `format_temp_hi(temp_c)` (Devanagari speech phrasing; zero `-`, `−`, or `°`).
  - `backend/src/hoarfrost/i18n/hi.py` and `en.py`: paired Hindi and English call templates for HIGH, WATCH, LOW (cool), warm night (`cold_risk=False`), and `INSUFFICIENT_DATA`, plus 10 PM re-check line.
  - `backend/src/hoarfrost/domain/advice.py`: `ActionItem`, `AdviceCatalog`, `HouseholdContext`, `CallScript`, `load_advice()`, `sanitize_name()` (strips control chars and `<`, `>`, `&`, collapses spaces, caps at 40 chars), `select_actions(module, level)`, `render_call(assessment, household, kind)` (`<= 3` sentences, `<= 320` Hindi chars, `simulated=True`, `hindi_reviewed=False`).
  - Tests: `backend/tests/unit/test_numbers_hi.py`, `test_advice.py`.
- **Verification:** 69 pytest tests passing, `TOTAL` coverage 96.61% (`numbers_hi` 100%, `advice` 98%, `i18n` 100%), `mypy --strict` clean on `domain/` & `ports/`.
- **Open item (Human Gate H4):** Fluent Hindi speaker must review `backend/config/advice.json` and `i18n/hi.py`, then set `reviewed_by`.

### L4 — Adapter: weather provider, cache semantics, replay fixtures (2026-12-20)

- **Role:** AWS Integration and Reliability Engineer (timeouts, caching, graceful degradation; Reliability & Performance Efficiency).
- **What now exists:**
  - `backend/src/hoarfrost/domain/errors.py`: `DomainError`, `NotFound`, `UpstreamUnavailable`.
  - `backend/src/hoarfrost/ports/weather.py`: `DataSource`, `CACHE_TTL` (12 h), `WeatherResult`, `CacheEntry` (with `is_expired(now)` checking `now >= expires_at`), `WeatherProvider`, `WeatherCache`.
  - `backend/src/hoarfrost/adapters/open_meteo.py`: `OpenMeteoProvider` (`wind_speed_unit=ms`, `timezone=Asia/Kolkata`, `past_days=1`, `forecast_days=3`, 3 s timeout, 2 retries with backoff+jitter on 429/5xx/transport errors, no retry on other 4xx, rounds coords to 2 dp, Pydantic + `m/s` unit check).
  - `backend/src/hoarfrost/adapters/replay.py`: `ReplayMetadata`, `list_replay_scenarios`, `ReplayProvider` (safe id check, Pydantic validation, `NotFound` on missing/invalid, never falls through to live).
  - `backend/src/hoarfrost/adapters/caching_weather.py`: `CachingProvider` (returns `cache` when `< 12 h`, fetches live when absent/expired, optional `prefer_live` falls back to valid cache on `UpstreamUnavailable`).
  - Human-run scripts (not run in CI): `scripts/fetch_replay.py`, `scripts/pick_demo_location.py`.
  - Fixtures: `backend/tests/fixtures/open_meteo_sample.json`, `replay_sample_cold.json` (synthetic unit-test fixture, NOT real historical weather).
  - Tests: `test_open_meteo.py`, `test_replay.py`, `test_caching_weather.py`, `backend/tests/contract/test_open_meteo_network.py` (`@pytest.mark.network`).
- **Open item (Human Gate H3):** Run `scripts/fetch_replay.py` against the Open-Meteo archive API for a real cold night (verifying engine returns `HIGH`) and run `scripts/pick_demo_location.py` to choose and record the default demo location in `docs/adr/`.

### L5 — Persistence and API: households and tonight assessment (2026-12-20)

- **Role:** AWS Serverless Data Engineer (DynamoDB single-table, API Gateway, Lambda Powertools; Security, Reliability, Cost Optimisation).
- **Single-table schema (`docs/architecture.md` & `ARCHITECTURE.md` §6):**
  - `HH#{id}` / `PROFILE` (TTL 14 days)
  - `INDEX#HOUSEHOLDS` / `HH#{id}` (TTL 14 days)
  - `HH#{id}` / `ASSESS#{anchor}#{kind}` (TTL 7 days)
  - `CACHE#{lat},{lon}` / `FORECAST#{anchor}` (TTL 12 hours; checked explicitly on every read)
  - `HH#{id}` / `COUNTER#{yyyymmdd}#{name}` (TTL 2 days; caps: `calls: 50`, `questions: 30`)
  - Reserved: `CALL#`, `ACT#`, `JOB#`.
- **What now exists:**
  - `backend/src/hoarfrost/domain/households.py`, `ports/store.py`, `adapters/memory_store.py`, `adapters/dynamo_store.py` (`DynamoStore` + `StoreWeatherCache`).
  - `backend/src/hoarfrost/handlers/api.py`: `GET /health`, `POST /households` (256 KB cap, India bbox, strict Pydantic, rejects HTML/emoji/control-only names per `S2`), `GET /households/{id}` (400 malformed, 404 unknown/expired), `GET /tonight/{id}` (`CachingProvider(OpenMeteoProvider)`, returns 200 `INSUFFICIENT_DATA` if weather down and no cache). Logs contain only `request_id` and SHA-256 `hh_ref` (no PII/full coords).
  - `backend/build_lambda.py` now bundles `backend/config/` (`thresholds.json`, `advice.json`, `banned_terms.json`) and `domain/config.py` + `domain/advice.py` resolve both local and Lambda `/var/task/config/` paths.
  - `template.yaml`: explicit `POST /households`, `GET /households/{id}`, `GET /tonight/{id}` + `$default` fallback; least-privilege DynamoDB IAM (`GetItem`, `PutItem`, `UpdateItem`, `Query`, `DeleteItem`) on `HoarfrostTable.Arn`.
  - Tests: `test_dynamo_store.py` (moto), `test_households_api.py` (handler, TTL lag, weather-down, privacy log capture).
  - Regenerated `docs/openapi.json` and `web/src/api/schema.d.ts`.
- **Live deployment (`ap-south-1`, stack `hoarfrost`):**
  - `ApiUrl`: `https://sew7frfom2.execute-api.ap-south-1.amazonaws.com/prod`
  - `TableName`: `hoarfrost-HoarfrostTable-1NTN1TJRV2CJP`
  - `BucketName`: `hoarfrost-hoarfrostbucket-kyqvbu6ktlnb`
  - Live smoke ladder: `S0 PASS`, `S1 PASS`, `S1b PASS`, `S2 PASS` (201 + 7 invalid 400s), `S3 PASS` (200/404/400), `S4 PASS` (`source=live level=LOW`).
- **Error codes used:** `invalid_input` (400/405/409), `not_found` (404), `internal` (500).
- **Note:** `scripts/smoke.py` `S2` enforces rejecting emoji & HTML names at `POST /households`; `domain/advice.py` `sanitize_name` remains defense-in-depth.

### L6 — Voice out: Polly audio cached in S3 (2026-12-20)

- **Role:** AWS AI Services Engineer (Amazon Polly, S3 presigned URLs; Security, Performance Efficiency, Cost Optimisation).
- **Audio key scheme:** `audio/{sha256(voice_id|engine|text)}.mp3`. DynamoDB stores `audio_key` only (never presigned URLs); 15-minute (`900 s`) presigned GET URLs are regenerated on every response.
- **Call & action item shapes:**
  - `HH#{id}` / `CALL#{anchor}#{kind}` (TTL 7 days, conditional `attribute_not_exists` write for idempotency under concurrent calls).
  - `HH#{id}` / `ACT#{anchor}#{action_id}` (TTL 7 days, conditional write, initial `status: "pending"` for L8).
- **What now exists:**
  - `backend/src/hoarfrost/ports/speech.py`: `Synthesizer`, `AudioObjectStore`.
  - `backend/src/hoarfrost/adapters/polly.py`: `PollySynthesizer` (`Kajal`, `neural`, `hi-IN`, `mp3`, `TextType="text"` only, 5 s timeout, 2 retries with backoff+jitter, rejects `>1500` chars before calling Polly).
  - `backend/src/hoarfrost/adapters/audio_cache.py`: `make_audio_key`, `AudioCache`, `S3AudioStore` (explicit regional `s3.{region}.amazonaws.com` `s3v4` virtual-hosted endpoint — fixes `AuthorizationQueryParametersError` on fresh `ap-south-1` buckets), `MemoryAudioStore`.
  - `POST /calls/{household_id}/run` in `handlers/api.py`: `kind` in `{"4pm", "8pm"}`, idempotent check before daily cap (`50/day` → `429`), Polly failure degrades cleanly to `audio_status: "unavailable"` with transcripts intact + Powertools `FallbackUsed{reason=polly}` metric.
  - `template.yaml`: `polly:SynthesizeSpeech` (commented `*`), S3 `GetObject`/`PutObject` on `audio/*`, S3 `ListBucket` conditioned on `s3:prefix: audio/*` (so missing keys return `404` instead of `403`).
  - Regenerated `docs/openapi.json` and `web/src/api/schema.d.ts`.
  - Smoke `S5` added to `scripts/smoke.py`.
- **Live verification (`ap-south-1`):** `S0`–`S5` ALL PASS (`S5: 200 idempotent audio_status=ready`). Sample MP3 downloaded from presigned URL: `audio/mpeg`, `20780` bytes, `b'ID3\x04'` header (saved in scratch for human listening check).

### L7 — Frontend shell and the judge path (2026-12-20)

- **Role:** AWS Amplify Hosting frontend engineer & WCAG 2.2 AA accessibility specialist (Performance Efficiency, Security headers, Accessibility).
- **What now exists (`web/`):**
  - `web/next.config.ts`: `output: "export"`, `trailingSlash: true`, `images: { unoptimized: true }`.
  - `web/src/app/layout.tsx` & `globals.css`: self-hosted `Noto_Sans_Devanagari` (`display: "swap"`), skip link, `<header>`/`<nav>`/`<main>`/`<footer>` landmarks, 44x44 px touch targets, `:focus-visible`, `prefers-reduced-motion`, zero `dangerouslySetInnerHTML`.
  - `web/src/lib/api.ts` & `format.ts`: typed client (`NEXT_PUBLIC_API_BASE`), `Asia/Kolkata` IST formatting, plain "why" sentence builder.
  - `web/src/components/`: `RiskBadge` (text + shape/symbol), `ProfileCard` (escaped plain text), `TonightPanel` (heuristic notice, `data_source` badge, numbers table, IST window), `CallPlayer` (`POST /calls/{id}/run`, `<audio controls>` no autoplay, `play()`/`onError` fallback, Hindi `lang="hi"` + English `lang="en"` transcripts always visible, unreviewed Hindi note).
  - Pages: `/` (judge path: pitch, honest notice, `"Try the demo"` creating Ramesh at `28.30, 74.96`, skeleton, error + Retry) and `/tonight/` (`useSearchParams` inside `<Suspense>`, parallel fetches, focus moved to loaded results).
  - `amplify.yml` + `docs/adr/0005-csp-and-headers.md` (Report-Only CSP + headers applied on Amplify app resource for manual deploys).
  - `docs/adr/0006-web-bundle-size.md` (honest note: `176.4 KB` gzip on `/` from Next 16 + React 19 baseline vs `RULES.md` Q-10's 150 KB target).
  - Tests: Vitest (`7 passed`), Playwright + `@axe-core/playwright` (`1 passed`, zero serious/critical violations on `/` and `/tonight/`, 320px viewport zero horizontal scroll).
- **Open items (H2 / deployment notes):**
  - `scripts/deploy.sh` and `DEPLOY.md` referenced in the L7 prompt do not exist in this repo.
  - No `hoarfrost` Amplify Hosting app exists yet (only `campuspilot`, untouched).
  - `template.yaml` `AllowedOrigin` is currently `http://localhost:3000`; when the Amplify app is created in H2, update `AllowedOrigin` to the Amplify URL (and rebuild web with `NEXT_PUBLIC_API_BASE`).
- **Live bugs caught & fixed during L7 E2E browser smoke:**
  1. `Fn::If` inside `HoarfrostHttpApi.CorsConfiguration.AllowOrigins` caused SAM to emit a malformed `x-amazon-apigateway-cors` array, setting live `CorsConfiguration: null`; replaced with a plain single-element list `[!Ref AllowedOrigin]` (regression test added in `test_template_routing.py`).
  2. API Gateway forwarded `OPTIONS` preflights to Lambda `$default`, returning `405`; updated `handle_not_found` in `handlers/api.py` to return `204` on `OPTIONS` for known routes (`test_households_api.py`).
  - Live end-to-end Playwright flow (`http://localhost:3000/` → live `ap-south-1` API) printed `LIVE_E2E_OK` with `hasAudio: true`.

### L8 — Closed loop: action confirmation state machine (2026-12-20)

- **Role:** AWS Serverless Developer (idempotent writes, state transitions; Reliability & Security).
- **What now exists:**
  - `backend/src/hoarfrost/domain/actions.py`: `ActionStatus`, `InvalidTransition`, `ActionSummary`, `transition_action(current, target)` (repeat same state is no-op `200`; `done <-> skipped` raises `InvalidTransition` → `409 invalid_transition`), `summarize_actions()`.
  - `ports/store.py`, `adapters/memory_store.py`, `adapters/dynamo_store.py`: `get_action`, `list_actions`, `update_action_status` (conditional `#st = :expected` write; top-level `status` attribute alongside `payload_json`).
  - `handlers/api.py`: `POST /actions/{household_id}/{action_id}/confirm` (emits Powertools `ActionsConfirmed` metric; unknown or cross-household action → `404`), plus live action statuses & summary overlaid on `GET /tonight/{id}` (`action_statuses`, `action_summary`) and `POST /calls/{id}/run` (`actions[].status`, `action_summary`).
  - `template.yaml`: explicit `ActionsConfirmPost` route (`/actions/{id}/{action_id}/confirm`).
  - `web/src/components/ActionChecklist.tsx`: `Done / हो गया` and `Skip / छोड़ा` buttons with `aria-pressed`, optimistic update with rollback on error, `aria-live="polite"` `"Saved"` announcement, focus stays on pressed button, text summary `"X of Y actions done"`.
  - Tests: `test_actions.py`, `test_actions_api.py` (including concurrent `done` vs `skipped` → `[200, 409]`), `ActionChecklist.test.tsx`, updated `web/e2e/main.spec.ts` (Playwright + axe).
  - Smoke `S7` uses Kufri/Shimla (`31.10, 77.26`) where live tonight is `HIGH` (confirmed via `scripts/pick_demo_location.py`: `MIN_T2M 1.9`, `T_GND 0.0`).
- **Live verification (`ap-south-1`):** `S0`–`S7` ALL PASS (`S7: 200/200/409/404/404 summary=1/2 done`).

### L9 — Live and replay modes (2026-12-20)

- **Role:** AWS Site Reliability Engineer (data-source modes, observability; Reliability & Operational Excellence).
- **What now exists:**
  - `backend/src/hoarfrost/adapters/replay.py`: dual local/Lambda fixtures path resolution (`tests/fixtures` locally, `fixtures/` in SAM artifacts) + `load_replay_metadata()`.
  - `backend/build_lambda.py`: bundles `backend/tests/fixtures/replay_*.json` into `<artifacts_dir>/fixtures/`.
  - `backend/src/hoarfrost/handlers/api.py`: `GET /scenarios` (lists `id`, `label`, `place`, `night_date`, `source_url`), per-request `scenario` support on `GET /tonight/{id}` (`?scenario=<id>`) and `POST /calls/{id}/run` (`{"scenario": "<id>"}`). Unknown/empty/invalid scenario returns `404` and never falls back to live (`E7`). Replay assessments (`replay-{id}`), calls (`{kind}-replay-{id}`), and action IDs (`replay_{id}_{action_id}`) are isolated from live data. Emits `AssessmentsRun` metric and logs `data_source` + `scenario_id`.
  - `template.yaml`: explicit `ScenariosGet` route (`GET /scenarios`).
  - `web/src/components/ReplayBanner.tsx`: persistent `role="status"` banner with icon and dashed border (`"Replay of a recorded night: <place>, <date>. Not live data."`).
  - `web/src/app/tonight/TonightClient.tsx` & `web/src/components/CallPlayer.tsx`: accessible data-mode `<select>` (`Live now` / recorded nights), top replay banner, repeated transcript banner, and `document.title` update when replay is active.
  - Tests: `backend/tests/unit/test_scenarios_api.py`, `test_template_routing.py`, `Tonight.test.tsx`, `web/e2e/main.spec.ts` (replay flow + axe + 320px).
  - `README.md`: demo flow updated (starts in Live mode at default cold demo location, switches to labelled replay for deterministic HIGH night).
- **Note on H3:** The bundled `replay_sample_cold.json` fixture is honestly labelled synthetic test data (`source_url: "synthetic://unit-test-fixture"`). A real Open-Meteo archive cold-night fixture can be added via `scripts/fetch_replay.py` before recording the demo video.
- **Live verification (`ap-south-1`):** `S0`–`S8` ALL PASS (`S8: scenarios=1 replay=sample_cold/HIGH unknown=404 live=cache`).

### L10 — Livestock and heater modules via registry (2026-12-20)

- **Role:** AWS Serverless Developer extending a rules engine through configuration (Reliability & Operational Excellence).
- **What now exists:**
  - `backend/src/hoarfrost/domain/modules.py`: `ModuleRegistry` (`name -> ModuleRule`), `ModuleInput`, `ModuleResult`, `min_window_t2m_c()`, plus `frost_rule`, `livestock_rule` (calf + `min_t2m <= calf_trigger_c`), and `heater_rule` (`kind == "8pm"` + `charcoal`/`coal`/`wood` + `min_t2m <= heater_trigger_c`). Warm nights (`cold_risk=False`) and `INSUFFICIENT_DATA` silence all modules (`E9`).
  - `backend/src/hoarfrost/domain/households.py`: added `HeaterType.COAL = "coal"`.
  - `backend/config/advice.json` (`v1.1.0`, `reviewed_by: null`): added cited Hindi & English actions for `livestock` (NDMA Cold Wave guidance) and `heater` (AIIMS Delhi CO retrospective `PMC5848400`), calm tone, zero medical claims, zero banned terms.
  - `backend/src/hoarfrost/handlers/api.py`: `GET /tonight/{id}` accepts optional `kind` (`4pm`|`8pm`, default `4pm`, invalid → `400`); both `GET /tonight/{id}` and `POST /calls/{id}/run` evaluate the registry and include `modules[]` (plus module-sourced actions for `CALL`/`ACTION` items).
  - `web/src/components/ModuleCard.tsx`, `RiskBadge.tsx` (optional `label` prop so non-frost modules show `"Action needed"` instead of `"High frost risk"`), `TonightClient.tsx` (`Call time` selector + one `<ModuleCard />` per active module sharing the single numbers table, or calm `"No cold risk tonight"` card), `CallPlayer.tsx` (`kind` prop).
  - Tests: `backend/tests/unit/test_modules.py` (activation table, dummy-module extensibility, banned-terms + source check, `INSUFFICIENT_DATA`), `test_scenarios_api.py` (`kind=8pm` replay + invalid `kind` `400`), updated `test_actions_api.py` / `test_calls_api.py` (5 actions for Ramesh at 4 PM), `ModuleCard.test.tsx`, updated `web/e2e/main.spec.ts` (8 PM replay + axe + 320px).
- **Live verification (`ap-south-1`):** `S0`–`S9` ALL PASS (`S7: summary=1/5 done`, `S9: ramesh=['frost', 'livestock', 'heater'] wheat=['frost'] warm=0_modules`).

### A1 — In-app architecture page and drift guard (2026-12-20)

- **Role:** AWS Solutions Architect & technical author (Operational Excellence).
- **What now exists:**
  - `ARCHITECTURE.md`: updated to reflect **only what is built and deployed today (L0–L10 + A1)** — 6 Mermaid diagrams, 7 built API routes matching `docs/openapi.json`, and unbuilt wow layers (W1–W6, H2) separated under Roadmap (`RULES.md` H-10).
  - `scripts/render_diagrams.sh`: extracts Mermaid blocks and invokes `mmdc` with `--no-sandbox` puppeteer config when available.
  - `scripts/generate_arch_assets.py` & `docs/adr/0007-architecture-diagram-rendering.md`: deterministic fallback generating 6 accessible SVGs under `web/public/architecture/` plus `index.json` (with `architecture_sha256` and `generated_at_commit`).
  - `web/src/components/ArchitectureViewer.tsx` & `web/src/app/architecture/page.tsx`: static route `/architecture/`, zero Mermaid runtime bundle, TOC, keyboard-focusable horizontal scroll region, `alt` = summary, `<details>` `"Text version"` disclosure, automatic text fallback on image `onError` (`E37`), `"How it works"` footer link in `layout.tsx` (appears on `/` and `/tonight/`).
  - `scripts/verify_rules.py`: added `check_architecture_drift()` (`A-4`/`E36`) checking OpenAPI routes, `template.yaml` AWS services in system context, and `ARCHITECTURE.md` SHA-256 hash against `index.json` + SVGs.
  - `scripts/smoke.py`: added `S15` verifying `index.json`, all 6 SVGs, and `ARCHITECTURE.md` hash match.
  - Tests: `ArchitectureViewer.test.tsx` and Playwright + axe test on `/architecture/` (6 images loaded, `alt` text, all 6 `"Text version"` disclosures opened, zero serious/critical violations, 320px zero horizontal scroll).

### F3 — History API and past-trends page (2026-12-20)

- **Role:** AWS Serverless Data Engineer (DynamoDB single-table design, API Gateway, Lambda Powertools; Reliability & Cost Optimisation).
- **What now exists:**
  - `docs/contracts.md`: documented `GET /households/{id}/history?days=14` (`1..30`, default `14`, `history` daily cap `60`, `adherence_pct: float | null`, FR-10 honesty note).
  - `backend/src/hoarfrost/domain/history.py`: pure Pydantic models (`HistoryNight`, `HistorySummary`, `HistoryResponse`), strict `parse_history_days()`, `history_anchor_dates()`, `build_history_response()` mixing stored unexpired `ASSESS#{anchor}#tonight` and recomputed past weather (never persisting recomputed nights as live assessments).
  - `backend/src/hoarfrost/adapters/open_meteo.py`: added `fetch_past_hourly(lat, lon, past_days=...)` using Open-Meteo `/v1/forecast` `past_days` (clamped `1..92`, `forecast_days=1`, `wind_speed_unit=ms`, `timezone=Asia/Kolkata`).
  - `backend/src/hoarfrost/handlers/api.py`: added `GET /households/{id}/history` with UUID4 validation, `days` bounds (`E55`), daily cap (`history: 60`), per-date weather cache reuse (`CACHE#{lat},{lon}/FORECAST#{anchor}`), degraded stored-only fallback on weather failure (`E54`), `HistoryRequests` metric, and non-PII structured logging.
  - `template.yaml`, `docs/openapi.json`, `web/src/api/schema.d.ts`, `ARCHITECTURE.md`, and generated SVGs updated (`E36` drift guard passing). Restored justifying comments on `Resource: "*"` lines so `S-1` passes.
  - `web/src/components/HeatStrip.tsx` (accessible cells with icon, `H`/`W`/`L`/`?`, weekday/date, token colours), `web/src/components/TrendChart.tsx` (hand-written SVG vs threshold, `HIGH` markers, toggleable table), `web/src/app/trends/` (lazy static route, `Skeleton`, `< 3 nights` `E53`, `ErrorState`, offline banner, EN & HI summary templates flagged `reviewed: false`, FR-10 honesty notice). Enabled `Trends` in `navFlags.ts` and linked from `/tonight/`.
  - Tests: `backend/tests/unit/test_history_api.py`, `HeatStrip.test.tsx`, `TrendChart.test.tsx`, updated `ui.test.tsx`, Playwright + axe + `320px` check in `web/e2e/main.spec.ts`, smoke step `S17`.
  - Bundle size: `/trends/` route-own JS is `5.9 KB` gzip (well under `120 KB` FR-14 cap); `/` `181.3 KB`, `/tonight/` `186.4 KB`.
  - Note: H2 Amplify Hosting web deploy remains blocked by account app quota (`LimitExceededException`); backend deployed to `ap-south-1`.

### F4 — Advisor with rules and local Ollama providers, verified output (2026-12-20)

- **Role:** AWS Generative-AI Engineer (output verification, prompt-injection defence; Security & Reliability).
- **What now exists:**
  - `docs/contracts.md`: documented `POST /advisor/context` and `POST /advisor/verify` (ephemeral `ADVCTX#` 15-min TTL with no raw question or chat history stored; daily cap `questions: 30`).
  - `backend/src/hoarfrost/prompts/advisor_v1.py` (`advisor_v1.0.0`, `MAX_TOKENS=250`): strict JSON system prompt marking `<untrusted_question>` as untrusted data and escaping `<` / `>`.
  - `backend/src/hoarfrost/domain/verify.py`: pure sanitization, deterministic keyword intent matching (`L-3`), traceable `AdvisorFacts`, tight `extract_allowed_numbers()`, strict JSON + action ID + numeric (both `numbers_used` and inline prose) + banned-term/dose + Devanagari script verifier (`L-2`), and deterministic `advice.json` fallback.
  - `backend/src/hoarfrost/ports/store.py`, `adapters/memory_store.py`, `adapters/dynamo_store.py`: added TTL-checked `put_advisor_ctx` / `get_advisor_ctx` storing only `{lang, intent, prompt_version, scenario}` (no raw user speech/questions).
  - `backend/src/hoarfrost/handlers/api.py`, `template.yaml`, `docs/openapi.json`, `web/src/api/schema.d.ts`, `ARCHITECTURE.md` + SVGs: added `POST /advisor/context` and `POST /advisor/verify` (recomputing allowed sets from live household state on every verify; metrics `AdvisorVerified` / `AdvisorRejected{reason}`).
  - `web/src/lib/advisor/` (`types.ts`, `rulesProvider.ts`, `ollamaProvider.ts`): provider interface, default `rules` provider, optional `ollama` provider (localhost/`127.0.0.1` only, zero requests on load per `FR-7`, `{targetAddressSpace: "loopback"}`, 60 s abort `E62`, exact-origin PowerShell setup command never `*` per `FR-8`).
  - `web/src/app/advisor/`: segmented provider switch, language toggle, Hindi quality warning (`E64`), traceable facts strip, EN/HI question chips, `"Use my local AI"` button, error help panel (`E58`/`E59`), `aria-live="polite"` message list with verified/fallback badges, disclaimer. Enabled `Advisor` in `navFlags.ts` and linked from `/tonight/`.
  - Tests: `backend/tests/unit/test_advisor_verify.py`, `web/src/lib/advisor/ollamaProvider.test.ts`, updated `ui.test.tsx`, Playwright FR-7 test (zero `:11434` requests before click) + axe + `320px`, smoke step `S18`.
  - Bundle size: `/advisor/` route-own JS is `6.5 KB` gzip (well under `120 KB` FR-14 cap).
  - Note: H2 Amplify Hosting web deploy remains blocked by account app quota (`LimitExceededException`); backend deployed to `ap-south-1`. Cloud Bedrock (W6) is not built, so only `rules` and `ollama` providers ship.

### F5 — Crop suggestions and advisor shortlist (2026-12-20)

- **Role:** AWS Serverless Developer (configuration-driven rules, schema validation; Reliability & Security).
- **What now exists:**
  - `backend/config/crops.json`: 9 cold-season Indian crops (`potato`, `tomato`, `chilli`, `brinjal`, `maize`, `mustard`, `peas`, `chickpea`, `wheat`), all flagged `reviewed: false`. Verified FAO URL (`https://www.fao.org/4/y7223e/y7223e00.htm`) cited for `potato`, `tomato`, `wheat`; remaining 6 honestly marked `source: "unreviewed"` (`E66`). Zero doses or product names (`FR-11`).
  - `backend/src/hoarfrost/domain/crops.py`: Pydantic-validated `load_crops()` and deterministic `compute_crop_suggestions()` supporting both `CropClass` values and specific crop IDs, ranking exposed crops by recent nights at/below threshold, shortlisting strictly hardier classes from `crops.json`, and returning a friendly generic `"unreviewed"` entry for unknown crops (`E68`).
  - `backend/src/hoarfrost/handlers/api.py`: refactored `_compute_history()` so `GET /households/{id}/suggestions` reuses F3's 14-night history logic with zero duplication (`suggestions` daily cap `60`). Wired `consider` shortlist into `POST /advisor/context` and `POST /advisor/verify` plus `crop_switch` intent in `domain/verify.py` and `prompts/advisor_v1.py`.
  - `template.yaml`, `docs/contracts.md` (§10), `docs/openapi.json`, `web/src/api/schema.d.ts`, `ARCHITECTURE.md` + SVGs updated (`E36` drift guard green).
  - `web/src/components/CropSuggestionsCard.tsx`: two lists (exposed & hardier classes), class chips, source link or `"unreviewed"` chip, basis sentence, and KVK disclaimer; mounted on `/tonight/` (non-blocking fetch) and `/advisor/` (plus `"What should I grow instead?"` EN/HI chips).
  - Tests: `backend/tests/unit/test_crops_suggestions.py`, `CropSuggestionsCard.test.tsx`, smoke step `S19`.

### F6a — Saved farms on this device (2026-12-20)

- **Role:** AWS Amplify Hosting frontend engineer (Security pillar — data minimisation).
- **What now exists:**
  - `web/src/lib/savedFarms.ts`: single versioned `localStorage` key `hoarfrost.farms.v1` storing **only** `{id, first_name, place_label, last_opened}` per farm (allowlisted). All storage calls wrapped in `try/catch`; falls back to in-memory list with `storageFallback` notice (`E69`).
  - `web/src/app/farms/` (`FarmsClient.tsx`, `page.tsx`): `"My farms"` cards with Open, inline Rename (local label only), Forget, `"Add a farm"` profile form (`POST /households`), `"Try the demo"`, friendly `"This farm has expired"` card with Remove (`E70`), `"Forget all on this device"` (`E71`), and storage-unavailable notice (`E69`).
  - `web/src/components/ui/NavBar.tsx` & `Footer.tsx` (`ForgetAllButton.tsx`): farm switcher shown in `NavBar` once at least one farm exists; `"Sign in"` remains hidden until F6b; `"Forget all on this device"` reachable from footer too.
  - `web/src/app/page.tsx` & `TonightClient.tsx`: record demo/opened farms automatically in `savedFarms`.
  - Tests: `savedFarms.test.ts` (4-key allowlist, rename/forget/forget-all, storage-throw fallback), `FarmsClient.test.tsx`, updated `ui.test.tsx`, Playwright `/farms/` test (switcher, expired farm + Remove, Sign in hidden, keyboard Tab, axe clean, 320px safe).

### F7 — Minimal PWA manifest and offline service worker (2026-12-20)

- **Role:** AWS Amplify Hosting frontend engineer (Reliability).
- **What now exists:**
  - `web/public/manifest.webmanifest` + `web/public/icons/icon-192.png` and `icon-512.png`, linked via Next.js metadata & `viewport.themeColor` in `web/src/app/layout.tsx`.
  - `web/public/sw.js` & `web/src/components/ServiceWorkerRegister.tsx`: caches the app shell (`ignoreSearch` for `/tonight/?hh=...` navigation) plus `GET .../households/{id}` and `GET .../tonight/{id}` (never caches `POST` or `localhost:11434`). When offline, marks cached `/tonight` responses with `x-hoarfrost-offline-stale: true` and `x-hoarfrost-cached-at`.
  - `web/src/lib/api.ts` & `TonightClient.tsx`: surfaces `offline_stale` and renders a prominent `role="status"` banner in **English and Hindi**: `"Last updated HH:MM IST, you are offline."` / `"अंतिम अपडेट HH:MM IST, आप ऑफ़लाइन हैं।"` — stale data is never shown without this label.
  - Tests: `web/src/lib/offline.test.ts`, Playwright test validating `manifest.webmanifest`, both icons, `sw.js`, real `context.setOffline(true)` reload serving cached `/tonight/` with EN/HI offline stale banner, and axe clean (`8/8` passing).
  - **Note on web deploy:** `H2` Amplify Hosting app creation remains blocked by AWS account quota (`LimitExceededException` in `ap-south-1`), so `./scripts/deploy.sh web` cannot run until the account slot/quota is resolved; static build (`web/out/`) and local checks are ready.

### Polish & Analytics Pass (`PROMPT_POLISH.md`, D1–D6) (2026-12-20)

- **Role:** AWS Amplify Hosting frontend engineer & serverless Python engineer (WCAG 2.2 AA; Performance, Security, Reliability, Accessibility).
- **What now exists:**
  - **D1 — Analytics (`/analytics/` + `GET /households/{id}/analytics?months=1..12`):** pure domain aggregation (`domain/analytics.py`, daily cap `analytics: 30`), Open-Meteo Historical Archive API (`fetch_archive_range`) + `past_days=14` forecast gap fill, TTL-checked monthly cache (`CACHE#{lat},{lon}` / `MONTH#{yyyy-mm}#{crop_key}#{field_position}`), `MonthBarChart` SVG stacked HIGH/WATCH chart (with `role="img"` + table toggle), `HeatStrip`, `TrendChart`, pattern summary, Open-Meteo attribution, and `/trends/` redirect preserving `?hh=`.
  - **D2 — Finite slideshow & removals:** removed `"Pause slideshow / Play slideshow"` button and `"How it works"` link/copy everywhere (kept `/architecture/`). `HeroSlideshow` plays once and stops permanently on the last photo, pauses on hover/focus, and stays static under reduced-motion/Save-Data/2g (`ADR-0008`).
  - **D3 — Demo-only `/signup/` & `/login/`:** `DemoAuthForm` + `demoAuth.ts` (`hoarfrost.demo_auth.v1`) storing **only** `{name, signedInAt}` with `noValidate` and `"Demo mode: type anything and press the button."` note; never stores email/password; no Cognito.
  - **D4 — Dual themes (`dark` "night field" & `light` "paper"):** exact `3.2` CSS tokens, static pre-paint `web/public/theme-init.js` (zero `dangerouslySetInnerHTML`, `react/no-danger` clean), `ThemeToggle` (`aria-pressed`), `scripts/contrast_check.py` passing `41/41` checks across both themes.
  - **D5 — Anti-slop audit:** `scripts/anti_slop_audit.py` passes (`0 banned phrases, 0 purple hexes, 1 scrim-only gradient, 0 emoji`). Source Serif 4 + Inter + Noto Sans Devanagari, `6px` radii, flat rules, `tabular-nums`, `SampleReadingBand` with FAO link.
  - **D6 — Dynamic left sidebar:** `SidebarShell.tsx` (`240px`/`64px` desktop persisted in `localStorage`, `<1024px` focus-trapped drawer with Escape/backdrop close + instant snap `transition: none` so `320px` resize never overflows), wordmark-only top bar + `ThemeToggle` + drawer toggle.
  - **Architecture explainer (`/architecture/`):** 7 sections reading live metadata from `scripts/generate_build_meta.py` (`web/src/lib/buildMeta.json`), SVGs regenerated for `ARCHITECTURE.md` (`E36` drift guard green).
  - **Verification:** `ruff`, `eslint`, `prettier`, `mypy` (`37` files), `pytest` (`164 passed`, `89.80%` cov), `vitest` (`20` files, `49` tests), `verify_rules.py` (`9/9`), `contrast_check.py` (`41/41`), `anti_slop_audit.py` (pass), `next build` (`12/12` static routes), Playwright `10/10` (`36.0s`, zero serious/critical axe in BOTH dark & light themes, `320px` safe).
  - **Live AWS deploy (`ap-south-1`, stack `hoarfrost`):** `sam validate --lint`, `sam build`, `sam deploy` succeeded. Live smoke ladder `S0`–`S21` (`16/16`) PASS (`S21: months=12 high_12m=4 months=0/13 -> 400`, `4269.1 ms`).
  - **Screenshots:** `docs/screenshots/{home,tonight,analytics,architecture}-{dark,light}.png` (8 images captured & visually inspected).
  - **Blockers / Not run:** `./scripts/deploy.sh web` remains blocked by AWS Amplify app quota (`LimitExceededException` occupied by untouched `campuspilot` app). `lighthouse` CLI is not installed locally.









