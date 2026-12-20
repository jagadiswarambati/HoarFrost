# Contracts — Hoarfrost (Single Source of Truth)

> API shapes are generated from code into [`docs/openapi.json`](openapi.json) and TypeScript types into [`web/src/api/schema.d.ts`](../web/src/api/schema.d.ts). Never edit generated files by hand (`RULES.md` P-7).

---

## 1. Time semantics (E1, E2)

- **Timezone:** All domain and user-facing datetimes use `Asia/Kolkata` (IST, UTC+05:30). Lambda runs in UTC; **naive datetimes are rejected** in the domain layer.
- **Wire format:** ISO 8601 strings with explicit offset (for example `2026-12-20T16:00:00+05:30`).
- **Night anchor date (`night_anchor_date(now)`):**
  - If `now` (converted to `Asia/Kolkata`) has hour `< 7` (that is, `00:00` through `06:59:59 IST`), the anchor date is **yesterday** (`now.date() - 1 day`).
  - At or after `07:00 IST`, the anchor date is **today** (`now.date()`).
  - Examples: `02:00` → previous day; `06:59` → previous day; `07:00` → same day; `12:00`, `16:00`, `20:00` → same day.
- **Night window (`night_window(anchor_date)`):**
  - Starts at `anchor_date` `22:00:00+05:30`.
  - Ends at `anchor_date + 1 day` `07:00:00+05:30`.
  - 9 hourly slots (22:00, 23:00, 00:00, 01:00, 02:00, 03:00, 04:00, 05:00, 06:00 IST).
  - Minimum usable hours: **6 of 9**. Fewer than 6 returns `INSUFFICIENT_DATA` (`RULES.md` R-7).

---

## 2. Identifiers

| Entity | Format | Notes |
| --- | --- | --- |
| `household_id` | UUID4 lowercase hyphenated string | Capability token (no login); documented residual risk (`RULES.md` S-9) |
| `call_id` | Deterministic or UUID4 string (defined in L6) | Paired with `CALL#{anchor}#{kind}` conditional write for idempotency |
| `action_id` | Stable slug from `backend/config/advice.json` | e.g. crop/livestock/heater action ids (defined in L3/L10) |
| `job_id` | UUID4 lowercase hyphenated string | Async Transcribe job tracking (W4) |
| `request_id` | String from API Gateway / Lambda context | Echoed in logs and error responses |
| `group` | Slug matching `^[a-z0-9][a-z0-9_-]{0,31}$` | Optional extension-officer group identifier (W2) |

---

## 3. Error model and stable codes (`RULES.md` section 8)

> Note: `PROMPT.md` L0 references "RULES.md section 7"; in `RULES.md` v3 the error model is specified in **section 8**.

Every non-2xx API response uses this exact JSON envelope:

```json
{
  "error": {
    "code": "invalid_input",
    "message": "Plain-language explanation without stack traces or internal names.",
    "request_id": "req-id-from-gateway-or-lambda"
  }
}
```

| Code | Typical HTTP status | Meaning |
| --- | --- | --- |
| `invalid_input` | `400` | Validation failed, malformed JSON/id, extra field, oversize payload, out-of-bounds coordinates |
| `not_found` | `404` | Route, household, action, replay fixture, or job not found |
| `upstream_unavailable` | `502` / `503` | External dependency failed (when no fallback applies) |
| `rate_limited` | `429` | API Gateway throttling or per-household daily counter cap reached |
| `internal` | `500` | Unexpected error (never exposes stack traces, file paths, or internal symbols) |

Status conventions:
- `200` / `201`: success
- `202`: accepted (async job)
- `400`: invalid input
- `404`: not found
- `405`: wrong HTTP method (uses error model with `invalid_input` or equivalent message)
- `409`: conflict (for example marking an action `skipped` after `done` in L8)
- `429`: throttled / daily cap exceeded
- `502` / `503`: upstream unavailable
- `500`: unexpected internal error

---

## 4. Enums

Values are lowercase strings unless noted (`RiskLevel` is uppercase per `ARCHITECTURE.md` and `PROMPT.md` L2).

- **`RiskLevel` (`level`):** `HIGH`, `WATCH`, `LOW`, `INSUFFICIENT_DATA`
- **`CropClass` (`crop`):** `sensitive`, `moderate`, `hardy`
  - Specific crop names map to these classes in `backend/config/thresholds.json` (L2).
- **`AnimalType` (`animal`):** `none`, `calf`, `cattle`, `buffalo`, `goat`
- **`HeaterType` (`heater_type`):** `none`, `charcoal`, `wood`, `electric`, `gas`
- **`FieldPosition` (`field_position`):** `flat`, `low_lying`
- **`DataSource` (`data_source`):** `live`, `cache`, `replay`
- **`ActionStatus` (`status`):** `pending`, `done`, `skipped`
- **`CallKind` (`kind`):** `4pm`, `8pm`
- **`AudioStatus` (`audio_status`):** `ready`, `unavailable`
- **`Language` (`language`):** `hi-IN`

---

## 5. Field limits and validation ranges

| Field | Limit / range | Rule / E-ID |
| --- | --- | --- |
| JSON request body | At most 256 KB (262,144 bytes) | `RULES.md` S-6, E14 |
| Unknown fields | Rejected (`extra = "forbid"` in Pydantic) | `RULES.md` S-6, E14 |
| `first_name` | 1–40 chars after stripping control characters and trimming | E13 |
| `lat` | `6.0` to `38.0` degrees N (India bounding box) | `RULES.md` S-6, E8 |
| `lon` | `68.0` to `98.0` degrees E (India bounding box) | `RULES.md` S-6, E8 |
| `crops` | 0 to 5 items | E10 |
| `temp_2m_c`, `dew_point_c`, `soil_temp_c` | `−60.0` to `60.0` °C | E4 |
| `cloud_cover_pct` | `0.0` to `100.0` % | E4 |
| `wind_ms` | `0.0` to `60.0` m/s | E4 |
| `site_adjust_c` | `0.0` to `2.0` °C | E12 |
| Call script length (Hindi) | At most 3 sentences and 320 chars | L3 |
| Polly synthesis text | At most 1,500 chars (configurable via `MAX_TEXT_CHARS`) | L6, E21 |
| Voice upload size | 1 byte to 1.5 MB (1,572,864 bytes) | `RULES.md` S-4, E18 |
| Voice upload content types | `audio/webm`, `audio/mp4`, `audio/ogg` | `RULES.md` S-4, E24 |
| Household TTL | 14 days | `RULES.md` S-9, E16 |
| Assessment TTL | 7 days | L5 |
| Forecast cache TTL | 12 hours (checked explicitly on every read) | E6, R-5 |
| Counter TTL | 2 days | L5 |
| Daily call cap per household | 50 | `RULES.md` S-9, E16 |
| Daily question cap per household | 30 | `RULES.md` S-9, E16 |
| Daily history cap per household | 60 | F3, E16 |
| History `days` query parameter | Integer `1` to `30` (default `14`) | F3, E55 |
| Presigned GET URL expiry | At most 15 minutes (900 s) | `RULES.md` S-3 |
| Presigned POST URL expiry | At most 2 minutes (120 s) | `RULES.md` S-3 |

---

## 6. Rounding rules (E11)

- **Comparisons:** Always compare **unrounded** floating-point values against thresholds (`t_ground <= threshold`, `t_ground <= threshold + 1.5`, `abs(t_ground - threshold) < 1.0`, `dew_point <= 0`).
- **Coordinates:** Round `lat` and `lon` to **2 decimal places** before storage and outbound weather requests (`RULES.md` S-8).
- **Display (JSON / UI):** Temperatures shown rounded to 1 decimal place (display only).
- **Spoken Hindi text (`numbers_hi.py`, L3):** Round temperatures to the nearest **whole degree**; never emit `-`, minus sign `−`, or degree symbol `°` in spoken text.

---

## 7. Environment variables and configuration

All variables are listed in `.env.example` (names only). No secrets live in the repository or frontend bundle.

| Name | Where set | Default | Secret? |
| --- | --- | --- | --- |
| `AWS_REGION` | Lambda runtime / SAM / shell | — (decided in `docs/adr/0001-region.md`) | No |
| `LOG_LEVEL` | Lambda env / local `.env` | `INFO` | No |
| `POWERTOOLS_SERVICE_NAME` | Lambda env | `hoarfrost` | No |
| `POWERTOOLS_METRICS_NAMESPACE` | Lambda env | `Hoarfrost` | No |
| `STAGE_NAME` | SAM parameter / Lambda env | `prod` | No |
| `ALLOWED_ORIGIN` | SAM parameter / Lambda env | `http://localhost:3000` | No |
| `TABLE_NAME` | Lambda env (from SAM output) | — | No |
| `BUCKET_NAME` | Lambda env (from SAM output) | — | No |
| `POLLY_VOICE_ID` | Lambda env | `Kajal` | No |
| `POLLY_ENGINE` | Lambda env | `neural` | No |
| `BEDROCK_MODEL_ID` | Lambda env (W6) | — | No |
| `WEATHER_TIMEOUT_SECONDS` | Lambda env | `3` | No |
| `POLLY_TIMEOUT_SECONDS` | Lambda env | `5` | No |
| `BEDROCK_TIMEOUT_SECONDS` | Lambda env | `8` | No |
| `MAX_TEXT_CHARS` | Lambda env | `1500` | No |
| `NEXT_PUBLIC_API_BASE` | Amplify Hosting build env / `web/.env.local` | `http://localhost:8000` | No |

---

## 8. History endpoint contract (F3, FR-10, E53–E57)

- **Route:** `GET /households/{id}/history?days=14`
- **Query parameter:** `days` — optional integer `1` to `30` (default `14`). Non-integer or out-of-range values return `400` with `code: "invalid_input"` (E55).
- **Rate limit:** Per-household daily counter `history` (60 requests/day; `429 rate_limited`).
- **Response (`200 OK`):**
  - `nights[]` (oldest to newest, ending at `night_anchor_date(now)`):
    - `date`: ISO date (`YYYY-MM-DD`, anchor date)
    - `level`: `HIGH | WATCH | LOW | INSUFFICIENT_DATA`
    - `min_temp_c`: `float | null` (rounded to 1 decimal place for display)
    - `ground_temp_c`: `float | null` (rounded to 1 decimal place for display)
    - `threshold_c`: `float | null`
    - `data_source`: `"stored"` (unexpired `ASSESS#{anchor}#tonight`) or `"recomputed"` (Open-Meteo past weather run through the same pure `assess_night()` engine; **never** persisted as a live assessment)
    - `actions_done`: `int`
    - `actions_total`: `int`
  - `summary`:
    - `nights_at_risk`: `int` (count of nights with `level` in `HIGH`, `WATCH`)
    - `coldest_night`: `str | null` (anchor date of the coldest night with numeric temperature)
    - `coldest_temp_c`: `float | null` (`ground_temp_c`, rounded to 1 decimal place)
    - `adherence_pct`: `float | null` (`done / total * 100` rounded to 1 decimal across nights with actions; `null` when total actions is `0`)
  - `note`: plain-language honesty notice stating that past nights are recomputed from model weather data with the same rules, not sensor readings (and notes degraded mode if past weather failed, E54).

---

## 9. Advisor context and verification contract (F4, FR-6–FR-8, L-1–L-5, E58–E65)

- **Daily cap:** Per-household daily counter `questions` (30 requests/day; `429 rate_limited`).
- **No chat history stored on the server:** Only a 15-minute ephemeral verification record (`ADVCTX#{context_id}`) stores `lang`, `intent`, `prompt_version`, and optional `scenario` — never raw questions, transcripts, or model outputs.
- **`POST /advisor/context`:**
  - Request body: `{household_id, question (1..300 chars after stripping control chars), lang: "en"|"hi", scenario?: str|null}`
  - Response (`200 OK`): `{context_id, system_prompt, user_message, facts, allowed_action_ids, allowed_numbers, prompt_version, max_tokens, rules_answer}`
  - `user_message` wraps the sanitized question in `<untrusted_question>...</untrusted_question>` delimiters with angle brackets escaped.
  - `max_tokens` is `250` (`<= 300`, `RULES.md` C-2).
- **`POST /advisor/verify`:**
  - Request body: `{household_id, context_id, model_output}` (raw string; capped at 8,000 chars)
  - The verifier **always recomputes** `allowed_action_ids` and `allowed_numbers` from the household's current state (never trusts client values).
  - Response (`200 OK`):
    - Accepted: `{"verified": true, "text": "...", "used_action_ids": [...]}`
    - Rejected: `{"verified": false, "fallback_text": "...", "reason": "..."}`
  - Rejection checks: strict JSON (`{"text", "used_action_ids", "numbers_used"}`), non-empty text `<= 600` chars, action IDs subset of allowed set, numbers subset of allowed set (checked in both `numbers_used` and `text`), banned terms (doses, pesticide/medicine/product words, `ml`/`mg`/`kg`/etc.), and mostly Devanagari when `lang == "hi"`.

---

## 10. Crop suggestions contract (F5, FR-11, E66–E68)

- **Route:** `GET /households/{id}/suggestions`
- **Rate limit:** Per-household daily counter `suggestions` (60 requests/day; `429 rate_limited`).
- **Source of truth:** `backend/config/crops.json` (schema-validated at load; `>= 8` crops; `source` is an `https://` URL or literal `"unreviewed"`).
- **Response (`200 OK`):**
  - `exposed[]`: household crops ranked descending by recent nights at or below their threshold (last 14 nights via the same history computation as F3). Unknown crops return a friendly generic `"unreviewed"` entry (E68).
  - `consider[]`: hardier crop classes sourced **only** from `crops.json` (strictly hardier than the household's least-hardy crop class).
  - `basis`: human-readable basis string (e.g. `"14 nights (model weather data, recomputed with the same rules, not sensor readings)"`).
  - `disclaimer`: `"Educational. Confirm with your local KVK or agriculture department."`
- **Advisor integration:** `POST /advisor/context` includes the `consider` crop shortlist as allowed facts so `"what should I grow instead?"` answers strictly from `crops.json`.

---

## 11. Analytics endpoint contract (PROMPT_POLISH D1, 3.3)

- **Route:** `GET /households/{id}/analytics?months=12`
- **Query parameter:** `months` — optional integer `1` to `12` (default `12`). Out-of-range or non-integer values return `400` with `code: "invalid_input"`.
- **Rate limit:** Per-household daily counter `analytics` (30 requests/day; `429 rate_limited`).
- **Source & caching:**
  - `nights[]`: last 14 nights from the existing F3 history logic (`stored` or `recomputed`).
  - `months[]`: per-calendar-month frost aggregates recomputed via the pure `assess_night()` engine from Open-Meteo Historical Archive API (`https://archive-api.open-meteo.com/v1/archive`) plus recent forecast `past_days` gap fill. Closed past months are cached 365 days under `CACHE#{lat},{lon}` / `MONTH#{yyyy-mm}#{crop_key}#{field_position}`; current/recent months are cached 6 hours.
  - `summary`: `high_nights_12m`, `worst_month`, `coldest_c`, `coldest_date`, `this_winter_vs_last_pct` (computed only when both periods have ≥ 60 nights; else `null`), `first_frost_date`, `last_frost_date`, `longest_high_run`.
  - `threshold_c`, `crop`, `data_source: "recomputed"`, `note`.
