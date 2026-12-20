# Edge-case register

Source: `PROMPT.md` section 6. Every E-ID must have a test in its owning layer (or an honest "not built, roadmap" note in L11).

## Time and data

| ID | Edge case | Layer | Test |
| --- | --- | --- | --- |
| E1 | "Tonight" anchoring: at 02:00, 06:59, 07:00, 12:00, 16:00, 20:00 the right night is chosen (before 07:00 it is still last evening's night). | L2, L5 | `backend/tests/unit/test_timeutil.py` |
| E2 | Windows cross midnight; all datetimes are timezone-aware `Asia/Kolkata` (Lambda runs in UTC; never use naive datetimes). | L2 | `backend/tests/unit/test_timeutil.py`, `test_risk.py` |
| E3 | Missing hourly values; fewer than 6 usable of the 9 hours; all missing. | L2 | `backend/tests/unit/test_risk.py` |
| E4 | Units and impossible values: wind must be m/s; reject wind over 60 m/s, temperature outside −60..60, cloud outside 0..100. | L2, L4 | `backend/tests/unit/test_risk.py`, `test_open_meteo.py` |
| E5 | Weather API down, slow, 429, malformed, partial. | L4 | `backend/tests/unit/test_open_meteo.py` |
| E6 | Cache older than 12 hours is never used; cached data is labelled `cache`. DynamoDB TTL deletion lags, so reads must check expiry themselves. | L4, L5 | `test_caching_weather.py`, `test_dynamo_store.py`, `test_households_api.py` |
| E7 | Replay fixture missing or invalid; replay never mixes with live. | L4, L9 | `test_replay.py`, `test_scenarios_api.py`, smoke `S8` |
| E8 | Coordinates outside the supported area (India bounding box 6–38 N, 68–98 E) are rejected; sea points rejected only if the provider returns no data. | L4, L5 | `test_households_api.py` |
| E9 | Warm nights: a warm location gets LOW and a calm "no cold risk tonight" message, with no alarmism and no livestock or heater advice. | L2, L10 | `test_risk.py`, `test_modules.py`, smoke `S9` |
| E10 | Multi-crop households: the most sensitive crop decides the level; per-crop lines are shown; no crops means no frost module but livestock and heater still work. | L2, L10 | `test_risk.py`, `test_modules.py` |
| E11 | Boundary equality and rounding: compare unrounded values; round only for display; negative and decimal temperatures are spoken correctly in Hindi (no minus sign in spoken text). | L2, L3 | `backend/tests/unit/test_risk.py`, `test_numbers_hi.py` |
| E12 | Field position adjustment (`low_lying` makes the estimate colder by a bounded config amount) is bounded and tested. | L2 | `backend/tests/unit/test_risk.py`, `test_config.py` |

## Input and security

| ID | Edge case | Layer | Test |
| --- | --- | --- | --- |
| E13 | Names: Devanagari, emoji, leading spaces, HTML or script strings, very long; stored as plain text, escaped on screen, never interpreted as SSML. | L3, L5, L6 | `backend/tests/unit/test_advice.py` (L3 sanitization) |
| E14 | Bad requests: empty body, invalid JSON, wrong types, extra fields, oversize, unknown route, wrong method: all return the error model, never a 500. | L0 (contract), L1, L5 | `backend/tests/unit/test_health_api.py` (L0 resolver baseline) |
| E15 | Malformed ids return 400 or 404, never 500; ids of other households are indistinguishable from unknown ids. | L5 | `test_households_api.py` |
| E16 | Abuse: household creation, call generation and questions are throttled; demo households expire (TTL 14 days); per-household daily counters (calls 50, questions 30) return 429. | L5 | `test_dynamo_store.py` (counters, TTL) |
| E17 | CORS preflight works for the allowed origins only; S3 bucket CORS allows presigned POST from the allowed origin. | L1 | — |
| E18 | Presigned POST misuse: wrong content type, oversize, expired, client-chosen key. | W4 | — |
| E19 | Prompt injection through questions or transcripts; out-of-scope requests (doses, medicines). | W3, W4, W6 | — |
| E20 | Logs contain no PII, speech, transcripts, or full coordinates; errors expose no internals. | L5, L11 | `test_households_api.py` (caplog check) |

## Audio and voice

| ID | Edge case | Layer | Test |
| --- | --- | --- | --- |
| E21 | Polly failure or timeout; text over the character limit; content-hash cache; stored object keys, not URLs (sign on read, so URLs never expire in storage). | L3 (length), L6 | `test_advice.py`, `test_polly_and_audio.py`, `test_calls_api.py` |
| E22 | Audio autoplay blocked or fails; slow network; transcript always visible. | L6, L7 | `web/src/components/Tonight.test.tsx`, `e2e/main.spec.ts` |
| E23 | Microphone denied, absent, or page not on HTTPS; unsupported browser; recording empty or too long; silence. | W4 | — |
| E24 | Recording format differs by browser (Chrome and Edge webm, Safari mp4 until 18.4, Firefox may produce ogg): detect with `MediaRecorder.isTypeSupported`, send the real container type, map it to the Transcribe `MediaFormat` (`webm`, `mp4`, `ogg`). | W4 | — |
| E25 | Transcribe job slow (poll up to 45 s), FAILED, empty transcript, duplicate job names; cleanup of uploads and transcripts on every path. | W4 | — |
| E26 | Typed input in Devanagari, English, and romanised Hindi ("aaj raat pala padega kya"); normalisation of case, punctuation and nukta variants. | W3 | — |

## State and infrastructure

| ID | Edge case | Layer | Test |
| --- | --- | --- | --- |
| E27 | Idempotency: double clicks, retries and scheduler re-delivery create exactly one call item. | L6, W5 | `test_calls_api.py` (including concurrent threads) |
| E28 | Action state machine: done twice is a no-op; skipped after done is 409; unknown action is 404; an action id from another household is 404. | L8 | `test_actions.py`, `test_actions_api.py`, smoke `S7` |
| E29 | DynamoDB: conditional-check failures handled, throttling retried, item size, manual TTL check on read. | L5 | `test_dynamo_store.py` |
| E30 | Cold start, Lambda timeout, and the 30-second API Gateway limit. | L1, L5, W4 | — |
| E31 | Deploy edge cases: no hard-coded bucket names, account ids or regions; `CAPABILITY_IAM`; first deploy in a new account; arm64 wheels built in a container. | L0 (structure), L1 | `scripts/verify_rules.py` (L0 IAM scan hook) |

## Frontend and judge path

| ID | Edge case | Layer | Test |
| --- | --- | --- | --- |
| E32 | Next.js static export: `useSearchParams` needs a Suspense boundary; build-time API base; API down gives a friendly error; Hindi font fails to load; display times as IST regardless of device timezone. | L7 | `web/src/app/page.test.tsx`, `Tonight.test.tsx`, `e2e/main.spec.ts` |
| E33 | Judge path: a stranger opens the live URL in a private window, sees a one-click **Try the demo**, understands it in 30 seconds, and nothing depends on pre-seeded data (the page can create its own demo household). Two judges clicking at once cause no conflicts. | L7 | `web/src/app/page.test.tsx`, `e2e/main.spec.ts` |
| E34 | Accessibility: colour-blind use, screen reader, 200 % zoom, reduced motion, focus management after dynamic updates, `lang` attributes. | L7, L11 | `web/src/components/Tonight.test.tsx`, `e2e/main.spec.ts` (axe + 320px) |
| E35 | Honesty: replay banner, heuristic notice, "simulated call" label, and no claim without evidence. | L3, L7, L9 | `test_advice.py`, `test_scenarios_api.py`, `page.test.tsx`, `Tonight.test.tsx`, `e2e/main.spec.ts` |

## Architecture visibility

| ID | Edge case | Layer | Test |
| --- | --- | --- | --- |
| E36 | A diagram that no longer matches the system (drift): `scripts/verify_rules.py` compares routes and AWS services with `ARCHITECTURE.md`; unbuilt wow layers are removed or marked roadmap. | A1, L11 | `scripts/verify_rules.py` (`check_architecture_drift`) |
| E37 | A diagram image fails to load or the headless renderer is unavailable: the page shows the text version; committed SVGs mean the Amplify build needs no browser. | A1 | `ArchitectureViewer.test.tsx`, `docs/adr/0007-architecture-diagram-rendering.md` |
| E38 | A screen-reader or low-vision user cannot use an image-only diagram: every diagram has alt text, a numbered text description and a scrollable, keyboard-focusable region. | A1 | `ArchitectureViewer.test.tsx`, `e2e/main.spec.ts` (axe + 320px) |
