# ARCHITECTURE.md — Hoarfrost

> The single source for how Hoarfrost is built. Diagrams are Mermaid, rendered by GitHub and exported to SVG for the in-app **/architecture** page (layer A1).
> If code and this file disagree, fix one of them in the same commit (`RULES.md` A-4).

**Current build status (L0–L10 + A1):** Every diagram below shows **only what is built and deployed today** (plus the local static Next.js export; Amplify Hosting H2 is pending). Unbuilt optional wow layers (W1–W6) are listed in the roadmap section at the bottom and intentionally omitted from the built-system diagrams (`RULES.md` H-10).

---

## 1. System context (built system)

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
    web["Next.js static export<br/>(Amplify Hosting H2 pending)"]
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

Notes:
- The browser fetches audio **directly from S3 using a short-lived (15 min) presigned GET URL**; stored DynamoDB records keep only the S3 object key.
- `ApiFunction` is a single Python 3.12 Lambda codebase (`x86_64`, 512 MB, 15 s timeout, X-Ray active tracing) built with `backend/build_lambda.py`.
- `replay_*.json` fixtures are bundled into Lambda for deterministic replay mode (`data_source: "replay"`), isolated per request from live weather.

---

## 2. Layered code architecture (hexagonal)

```mermaid
flowchart TB
    subgraph handlers["handlers/ (thin: parse, validate, call, format)"]
        h1["api.py"]
    end
    subgraph domain["domain/ (PURE: no boto3, no HTTP, no clock)"]
        d1["models.py, timeutil.py, config.py"]
        d2["risk.py (heuristic engine)"]
        d3["modules.py (registry: frost, livestock, heater)"]
        d4["advice.py, numbers_hi.py, actions.py, households.py"]
    end
    subgraph ports["ports/ (Protocols)"]
        p1["WeatherProvider / WeatherCache"]
        p2["Store"]
        p3["Synthesizer"]
        p4["Clock"]
    end
    subgraph adapters["adapters/"]
        a1["open_meteo.py, caching_weather.py, replay.py"]
        a2["dynamo_store.py, memory_store.py"]
        a3["polly.py, audio_cache.py"]
    end
    handlers --> domain
    handlers --> ports
    domain --> ports
    adapters -. implements .-> ports
    handlers --> adapters
```

Dependencies point inward only. `domain/` imports nothing from `adapters/`, `handlers/`, `boto3`, or any HTTP client; `scripts/verify_rules.py` enforces this (`A-1`).

---

## 3. Main flow: the judge path ("Try the demo")

```mermaid
flowchart TD
    A["Open home page /"] --> B["Click Try the demo"]
    B --> C["POST /households<br/>demo profile: Ramesh"]
    C --> D{"Valid input and<br/>inside India box?"}
    D -- no --> E["400 error model, friendly message"]
    D -- yes --> F["Store household (TTL 14 days)"]
    F --> G["Navigate to /tonight/?hh=id"]
    G --> H["GET /tonight/{id}"]
    H --> I{"Data mode"}
    I -- live --> J["Open-Meteo (3 s timeout, 12 h cache)"]
    I -- cache --> K["Cached forecast, badge: cache"]
    I -- replay --> L["Bundled fixture, replay banner"]
    I -- unavailable --> M["INSUFFICIENT_DATA, honest notice"]
    J --> N["Risk engine + module registry"]
    K --> N
    L --> N
    N --> O["Numbers table + ModuleCard per active module"]
    O --> P["Click Play evening voice alert"]
    P --> Q["POST /calls/{id}/run"]
    Q --> R["Polly audio cached in S3 by SHA-256 key"]
    R --> S["Presigned GET + Hindi & English transcript"]
    S --> T["Mark actions Done or Skip"]
    T --> U["POST /actions/{id}/{action_id}/confirm (idempotent)"]
```

---

## 4. Data model (DynamoDB single table `hoarfrost`)

```mermaid
erDiagram
    HOUSEHOLD ||--o{ ASSESSMENT : has
    HOUSEHOLD ||--o{ CALL : has
    HOUSEHOLD ||--o{ ACTION : has
    HOUSEHOLD ||--o{ COUNTER : tracks
    INDEX_HOUSEHOLDS {
        string PK "INDEX#HOUSEHOLDS"
        string SK "HH#uuid4"
        number ttl "14 days"
    }
    HOUSEHOLD {
        string PK "HH#uuid4"
        string SK "PROFILE"
        string first_name
        string language
        number lat_rounded
        number lon_rounded
        number ttl "14 days"
    }
    FORECAST_CACHE {
        string PK "CACHE#lat,lon"
        string SK "FORECAST#anchor"
        number ttl "12 hours"
    }
    ASSESSMENT {
        string PK "HH#uuid4"
        string SK "ASSESS#anchor#kind"
        number ttl "7 days"
    }
    CALL {
        string PK "HH#uuid4"
        string SK "CALL#anchor#kind"
        string audio_key "S3 key, never a URL"
    }
    ACTION {
        string PK "HH#uuid4"
        string SK "ACT#anchor#action_id"
        string status "pending | done | skipped"
    }
    COUNTER {
        string PK "HH#uuid4"
        string SK "COUNTER#yyyymmdd#name"
        number count "calls 50, questions 30, history 60"
        number ttl "2 days"
    }
```

DynamoDB TTL deletion lags, so **every read checks `ttl` against the clock itself** (`RULES.md` R-5, `E6`, `E29`).

---

## 5. Risk engine and extensible module registry

```mermaid
flowchart TD
    F["Hourly forecast (22:00 to 07:00 IST)"] --> U{"At least 6 usable<br/>hours of 9?"}
    U -- no --> ID["INSUFFICIENT_DATA<br/>(no modules active)"]
    U -- yes --> W{"Warm night?<br/>min t2m > threshold + 6"}
    W -- yes --> LOW["LOW, cold_risk false<br/>(all modules silenced)"]
    W -- no --> R["delta_rad = A x (1 - cloud/100) x max(0, 1 - wind/B)"]
    R --> G["t_ground = t2m - delta_rad - site_adjust"]
    G --> FR["frost rule: crops present -> HIGH / WATCH / LOW"]
    F --> M["Night minimum t2m"]
    M --> CALF["livestock rule: calf + t2m <= 7 C"]
    M --> HEAT["heater rule: 8pm + charcoal/coal/wood + t2m <= 10 C"]
```

Thresholds live in `backend/config/thresholds.json` (`reviewed: false`, `source: "TODO"`). Copy lives in `backend/config/advice.json` (`reviewed_by: null`), with every action sourced. This is a **transparent rule-based heuristic**, not a validated agronomic model.

---

## 6. Security and graceful degradation

```mermaid
flowchart LR
    subgraph edge["Edge & validation"]
        E1["CORS: AllowedOrigin only"]
        E2["API GW throttle: 10 rps / burst 20"]
        E3["Pydantic strict, 256 KB cap, India box"]
    end
    subgraph deg["Graceful degradation"]
        W["Open-Meteo fails"] --> W1["Cache (<12 h) else INSUFFICIENT_DATA"]
        P["Polly fails"] --> P1["Text transcript, audio_status unavailable"]
        R["Unknown scenario"] --> R1["404 error model, never live fallback"]
        A["Action reversal"] --> A1["409 invalid_transition, atomic write"]
    end
    subgraph store["Storage hardening"]
        S1["DynamoDB least-privilege table ARN"]
        S2["S3 private, SSE, TLS-only, 1d/7d lifecycle"]
    end
    E1 --> E2 --> E3 --> deg --> store
```

Household IDs are random UUID4 capability tokens (no login), expiring after 14 days.

---

## 7. Built API routes (must match `docs/openapi.json`; checked by `scripts/verify_rules.py`)

| Route | Method | Layer | Purpose |
| --- | --- | --- | --- |
| `/health` | `GET` | L1 | Liveness, version, and region |
| `/scenarios` | `GET` | L9 | List replay weather fixtures |
| `/households` | `POST` | L5 | Create a data-minimised household profile |
| `/households/{id}` | `GET` | L5 | Read a household profile |
| `/households/{id}/history` | `GET` | F3 | Past nights (stored + recomputed model weather, `?days=1..30`) |
| `/households/{id}/suggestions` | `GET` | F5 | Deterministic crop exposure ranking and hardier options from `crops.json` |
| `/households/{id}/analytics` | `GET` | Polish D1 | Last 14 nights + 12-month recomputed frost aggregates (`?months=1..12`) |
| `/tonight/{id}` | `GET` | L5, L9, L10 | Explained assessment, `data_source`, `modules[]` (`?scenario=&kind=`) |
| `/calls/{id}/run` | `POST` | L6, L9, L10 | Generate idempotent simulated call and cached Polly MP3 |
| `/actions/{id}/{action_id}/confirm` | `POST` | L8 | Mark an action `done` or `skipped` (idempotent, `409` on reversal) |
| `/advisor/context` | `POST` | F4 | Build grounded, injection-hardened prompt context and deterministic rules answer |
| `/advisor/verify` | `POST` | F4 | Strictly verify untrusted model JSON output or return deterministic fallback |

---

## 8. Roadmap (NOT built today)

The following items from `PROMPT.md` are **not** deployed in AWS today and are therefore omitted from the built-system diagrams above:

- **H2:** Amplify Hosting app and custom origin (`AllowedOrigin` currently `http://localhost:3000`).
- **W1:** Historical surface-temperature calibration and backtest script.
- **W2:** Extension-officer group overview (`GET /groups/{group}/overview`, `POST /groups/{group}/refresh`).
- **W3:** Text and quick-question endpoint (`POST /questions/{id}`).
- **W4:** Hindi speech questions via Amazon Transcribe (`POST /voice/{id}/uploads`, `POST /voice/{id}/questions`, `GET /voice/jobs/{job_id}`). In `ap-south-1`, Transcribe returned `SubscriptionRequiredException` during L1 preconditions.
- **W5:** EventBridge Scheduler (16:00 & 20:00 IST), `ScheduledFunction`, and SQS DLQ.
- **W6:** Amazon Bedrock Converse verified phrasing layer (invocation unverified).
