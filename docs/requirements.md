# Requirements and traceability

Source: `PROMPT.md` section 5. Each layer updates the `Test` and `Status` columns as work is verified.

| ID | Requirement | Layers | Test | Status |
| --- | --- | --- | --- | --- |
| R1 | Compute an explained frost risk for a household's night | L2, L4, L5 | `test_risk.py`, `test_open_meteo.py`, `test_households_api.py`, smoke `S4` | Done (L5 live `S4` green) |
| R2 | Advice and call scripts in Hindi and English, always with transcript | L3 | `backend/tests/unit/test_advice.py`, `test_numbers_hi.py` | Done (L3) |
| R3 | Voice output (Hindi audio) with graceful fallback to text | L6 | `test_polly_and_audio.py`, `test_calls_api.py`, smoke `S5` | Done (L6 live `S5` green, `audio_status=ready`) |
| R4 | Household profile and assessment API with validation | L5 | `test_households_api.py`, `test_dynamo_store.py`, smoke `S2`-`S4` | Done (L5 live `S2`-`S4` green) |
| R5 | Accessible web app usable by a stranger in 30 seconds | L7 | `web/src/app/page.test.tsx`, `Tonight.test.tsx`, `e2e/main.spec.ts` (axe) | Done (L7; Amplify deploy H2 pending) |
| R6 | Closed loop: actions confirmed done or skipped | L8 | `test_actions.py`, `test_actions_api.py`, `ActionChecklist.test.tsx`, `e2e/main.spec.ts`, smoke `S7` | Done (L8 live `S7` green) |
| R7 | Live and replay data modes, replay always labelled | L4, L9 | `test_open_meteo.py`, `test_replay.py`, `test_caching_weather.py`, `test_scenarios_api.py`, `Tonight.test.tsx`, `e2e/main.spec.ts`, smoke `S8` | Done (L9 live `S8` green; H3 real archive fixture optional) |
| R8 | Livestock and heater modules from the same engine | L10 | `test_modules.py`, `test_scenarios_api.py`, `ModuleCard.test.tsx`, `e2e/main.spec.ts`, smoke `S9` | Done (L10 live `S9` green) |
| R9 | Credibility: fitted parameters, backtest, sourced facts | W1, L12 | — | Not started (W1/L12) |
| R10 | Group view for scale | W2 | — | Not started (W2) |
| R11 | Questions by text and quick questions | W3 | — | Not started (W3) |
| R12 | Questions by Hindi speech | W4 | — | Not started (W4) |
| R13 | Scheduled 4 PM and 8 PM runs | W5 | — | Not started (W5) |
| R14 | Verified LLM phrasing | W6 | — | Not started (W6) |
| R15 | Security and privacy | all, audited in L11 | `scripts/verify_rules.py` (baseline scans) | In progress (L0 baseline) |
| R16 | Reliability and graceful degradation | all, audited in L11 | — | Not started |
| R17 | Operations: logs, metrics, alarms, runbook | L1, L11 | `scripts/smoke.py` (`S0`), `.github/workflows/ci.yml` | In progress (L0 skeleton) |
| R18 | Cost and sustainability | L1, L11 | — | Not started (L1) |
| R19 | Docs, demo pack, preflight, submission | L12 | `scripts/verify_rules.py` (root docs check) | In progress (L0 docs) |
| R20 | Architecture flowcharts visible in the website (`/architecture`) and generated from `ARCHITECTURE.md` | A1 | `ArchitectureViewer.test.tsx`, `e2e/main.spec.ts`, `verify_rules.py` (E36), smoke `S15` | Done (A1; Amplify H2 deploy pending) |
