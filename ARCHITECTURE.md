# ARCHITECTURE.md — Hoarfrost

> The single source for how Hoarfrost is built. Diagrams are Mermaid, rendered by GitHub and exported to SVG for the in-app **/architecture** page (layer A1).
> If code and this file disagree, fix one of them in the same commit. Rules are in `RULES.md`; build steps are in `PROMPT.md`.

**Status legend used in every diagram:** solid box = core (L0–L10); dashed box = optional wow layer (W1–W6), built only if the README says so.

> **Current build status (L0):** Foundation and contracts only. All AWS resources, API routes beyond `GET /health`, domain engine, adapters, and UI pages shown below are **roadmap / planned for L1+** until marked built in `README.md`.

---

## 1. System context (who talks to what)

```mermaid
flowchart LR
    farmer(["Household<br/>phone browser"])
    officer(["Extension officer<br/>(W2, synthetic data)"])
    subgraph aws["AWS account (one region)"]
        amplify["Amplify Hosting<br/>static Next.js app"]
        api["API Gateway<br/>HTTP API"]
        lambda["Lambda (Python 3.12)<br/>ApiFunction + ScheduledFunction"]
        ddb[("DynamoDB<br/>single table")]
        s3[("S3 private bucket<br/>audio, uploads, transcripts")]
        polly["Polly<br/>voice Kajal hi-IN neural"]
        sched["EventBridge Scheduler<br/>16:00 and 20:00 IST"]
        dlq[("SQS DLQ")]
        tr["Transcribe hi-IN"]:::wow
        bed["Bedrock Converse"]:::wow
        cw["CloudWatch<br/>logs, metrics, alarms, X-Ray"]
    end
    meteo["Open-Meteo<br/>forecast and archive APIs"]
    farmer -->|HTTPS| amplify
    officer -->|HTTPS| amplify
    amplify -->|fetch JSON| api
    api --> lambda
    lambda --> ddb
    lambda --> s3
    lambda --> polly
    lambda -->|timeout 3 s, cached| meteo
    lambda -.-> tr
    lambda -.-> bed
    sched -->|invoke| lambda
    sched -->|failed events| dlq
    lambda --> cw
    farmer -->|presigned GET audio| s3
    farmer -.->|presigned POST voice| s3
    classDef wow stroke-dasharray: 5 5
```

Notes:
- Extension-officer view (W2) uses `GET /groups/{group}/overview` and `POST /groups/{group}/refresh`; data is synthetic and labelled.
- The browser fetches audio **directly from S3 with a short-lived presigned URL**; it never gets bucket credentials.
- Lambda appears as one box for readability. It is **one codebase, two functions**, each with its own least-privilege role.

---

## 2. Layered code architecture (hexagonal)

```mermaid
flowchart TB
    subgraph handlers["handlers/ (thin: parse, validate, call, format)"]
        h1["api.py"]
        h2["scheduled.py"]
    end
    subgraph domain["domain/ (PURE: no boto3, no HTTP, no clock)"]
        d1["models"]
        d2["risk engine"]
        d3["modules: livestock, heater"]
        d4["advice and intents"]
    end
    subgraph ports["ports/ (Protocols)"]
        p1["WeatherProvider"]
        p2["Store"]
        p3["Speech"]
        p4["Phraser"]
        p5["Clock"]
    end
    subgraph adapters["adapters/"]
        a1["Open-Meteo"]
        a2["DynamoDB"]
        a3["Polly + S3"]
        a4["Transcribe"]
        a5["Bedrock"]
        a6["in-memory fakes (tests)"]
    end
    handlers --> domain
    handlers --> ports
    domain --> ports
    adapters -. implements .-> ports
    handlers --> adapters
```

Dependencies point inward only. `domain/` imports nothing from `adapters/`, `handlers/`, `boto3` or an HTTP client; a test enforces it.

---

## 3. Main flow: the judge path ("Try the demo")

```mermaid
flowchart TD
    A["Open home page"] --> B["Click Try the demo"]
    B --> C["POST /households<br/>demo profile: potato, calf, charcoal heater"]
    C --> D{"Valid input and<br/>inside India box?"}
    D -- no --> E["400 error model, friendly message"]
    D -- yes --> F["Store household, ttl 14 days"]
    F --> G["Navigate to /tonight?hh=id"]
    G --> H["GET /tonight/id"]
    H --> I{"Forecast available?"}
    I -- live --> J["Open-Meteo, 3 s timeout, cache 12 h"]
    I -- cache --> K["Cached forecast, badge: cache"]
    I -- replay --> L["Fixture, badge: replay"]
    I -- none --> M["INSUFFICIENT_DATA, say so"]
    J --> N["Risk engine: explained numbers"]
    K --> N
    L --> N
    N --> O["Advice from advice.json<br/>crop, calf, heater"]
    O --> P["Show level as text and icon,<br/>numbers table, why sentence"]
    P --> Q["Click Play evening voice alert"]
    Q --> R["POST /calls/id/run"]
    R --> S["Polly audio cached in S3 by content hash"]
    S --> T["Presigned GET, audio plus Hindi and English transcript"]
    T --> U["Mark each action done or skipped"]
    U --> V["POST /actions/id/action_id/confirm, idempotent"]
```

---

## 4. Scheduled flow (4 PM and 8 PM) — wow layer W5

```mermaid
flowchart LR
    S1["EventBridge Scheduler<br/>cron, Asia/Kolkata"] -->|retry policy| L["ScheduledFunction"]
    S1 -->|exhausted retries| Q[("SQS DLQ")]
    Q --> AL["CloudWatch alarm on depth"]
    L --> LS["List households<br/>skip expired"]
    LS --> LOOP{"For each household"}
    LOOP --> AS["Assess tonight"]
    AS --> WR["Conditional write<br/>household, date, kind"]
    WR -->|exists| SKIP["Skip: idempotent"]
    WR -->|new| PL["Pre-generate Polly audio"]
    PL --> DONE["Call ready when user opens app"]
    LOOP -->|one fails| ISO["Log, metric, continue with others"]
```

One household failing never stops the others.

---

## 5. Voice question flow (wow layers W3 and W4)

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as API Gateway + Lambda
    participant S as S3
    participant T as Transcribe hi-IN
    participant D as Domain intents and advice
    B->>B: pick recorder format with MediaRecorder.isTypeSupported (webm, mp4 or ogg)
    B->>A: POST /voice/id/uploads
    A-->>B: presigned POST (1.5 MB max, audio types only)
    B->>S: upload recording
    B->>A: POST /voice/id/questions
    A->>T: StartTranscriptionJob (MediaFormat mapped)
    A-->>B: 202 with job_id
    loop poll up to 45 s
        B->>A: GET /voice/jobs/job_id
        A->>T: GetTranscriptionJob
    end
    A->>D: transcript is UNTRUSTED data, keyword intent match
    D-->>A: answer built from advice.json
    A-->>B: Hindi and English text plus audio URL
    A->>S: delete upload and transcript after use
```

If the microphone is denied or Transcribe fails, the same screen offers quick-question buttons and typed input (W3).

---

## 6. Data model (DynamoDB single table `hoarfrost`)

```mermaid
erDiagram
    HOUSEHOLD ||--o{ ASSESSMENT : has
    HOUSEHOLD ||--o{ CALL : has
    HOUSEHOLD ||--o{ ACTION : has
    HOUSEHOLD ||--o{ QUESTION : has
    FORECAST_CACHE {
        string partition_key "CACHE#lat,lon"
        string sort_key "FORECAST#anchor"
        number ttl "12 hours"
    }
    INDEX_HOUSEHOLDS {
        string partition_key "INDEX#HOUSEHOLDS"
        string sort_key "HH#uuid4"
        number ttl "14 days"
    }
    HOUSEHOLD {
        string partition_key "HH#uuid4"
        string sort_key "PROFILE"
        string first_name
        string language
        number lat_rounded
        number lon_rounded
        number ttl "14 days"
    }
    ASSESSMENT {
        string partition_key "HH#uuid4"
        string sort_key "ASSESS#anchor#kind"
        number ttl "7 days"
    }
    COUNTER {
        string partition_key "HH#uuid4"
        string sort_key "COUNTER#yyyymmdd#name"
        number count "calls 50, questions 30"
        number ttl "2 days"
    }
    CALL {
        string partition_key "HH#uuid4"
        string sort_key "CALL#date#kind"
        string audio_key "S3 key, never a URL"
    }
    ACTION {
        string partition_key "HH#uuid4"
        string sort_key "ACT#date#action_id"
        string status "pending done skipped"
    }
```

(`ASSESSMENT` and `QUESTION` are items under the household partition. TTL deletion lags by days, so **every read checks expiry itself**.)

---

## 7. Risk engine (the decision is deterministic code, never the model)

```mermaid
flowchart TD
    F["Hourly forecast for night window<br/>22:00 to 07:00 IST"] --> U{"At least 6 usable<br/>hours of 9?"}
    U -- no --> ID["INSUFFICIENT_DATA"]
    U -- yes --> W{"Warm night?<br/>min t2m above threshold + 6"}
    W -- yes --> LOW["LOW, cold_risk false"]
    W -- no --> R["delta_rad = A x (1 - cloud/100) x max(0, 1 - wind/B)"]
    R --> G["t_ground = t2m - delta_rad - site_adjust"]
    G --> C{"Compare with crop threshold<br/>worst crop decides"}
    C -- "t_ground at or below T" --> HIGH["HIGH"]
    C -- "at or below T + 1.5" --> WATCH["WATCH"]
    C -- otherwise --> LOW2["LOW"]
    F --> M["Night minimum t2m"]
    M --> CALF{"At or below 7 C?"}
    CALF -- yes --> CA["Calf cold-stress advice"]
    M --> HEAT{"At or below 10 C?"}
    HEAT -- yes --> HA["Charcoal heater safety nudge"]
```

Thresholds (starting values, flagged `reviewed: false` until a KVK or agriculture-university source confirms them): sensitive crop 1.0 C, moderate 0.0 C, hardy -2.0 C. Defaults A = 3.0, B = 4.0, replaced by fitted values if W1 is built. This is a **heuristic**, not a validated agronomic model, and the UI says so.

---

## 8. Security and trust boundaries

```mermaid
flowchart LR
    subgraph untrusted["Untrusted"]
        br["Browser"]
        sp["Typed or spoken question"]
        om["Open-Meteo response"]
    end
    subgraph edge["Edge controls"]
        cors["CORS: Amplify origin + localhost only"]
        thr["API throttling"]
        val["Pydantic validation, unknown fields rejected,<br/>256 KB body cap, India bounding box"]
    end
    subgraph inside["Trusted compute"]
        fn["Lambda roles: least privilege,<br/>named ARNs"]
        ver["LLM verifier: allowed action ids,<br/>numbers within assessment, Devanagari, banned terms"]
    end
    subgraph data["Data"]
        ddb2[("DynamoDB: no phone, no exact address,<br/>coords rounded to 2 dp")]
        s32[("S3: Block Public Access, SSE,<br/>TLS-only, lifecycle 1 day uploads")]
    end
    br --> cors --> thr --> val --> fn
    sp --> val
    om -->|schema-checked| fn
    fn --> ver
    fn --> ddb2
    fn --> s32
```

Household ids are random UUID4 capability tokens (no login). That is a documented residual risk in `docs/threat-model.md`.

---

## 9. Graceful degradation

```mermaid
flowchart LR
    W["Open-Meteo fails"] --> W1["Cached forecast up to 12 h, badge: cache"] --> W2["None: INSUFFICIENT_DATA, honest message"]
    P["Polly fails"] --> P1["Text and transcript, audio_status unavailable"]
    BR["Bedrock fails"] --> BR1["Hindi template, metric FallbackUsed"]
    TR["Transcribe fails or mic denied"] --> TR1["Quick questions and typed input"]
    DY["DynamoDB throttled"] --> DY1["429 or 503 error model, client retry"]
```

---

## 10. Deployment and delivery pipeline

```mermaid
flowchart LR
    dev["Developer or AI agent"] -->|commit per layer| gh["GitHub"]
    gh --> ci["GitHub Actions CI<br/>ruff, mypy, pytest, openapi drift,<br/>sam validate, web lint, types, tests, axe"]
    gh -->|webhook| amp["Amplify build<br/>NEXT_PUBLIC_API_BASE at build time"]
    amp --> web["Static site on CDN"]
    dev -->|"sam build, sam deploy"| cfn["CloudFormation stack"]
    cfn --> res["API, Lambdas, table, bucket,<br/>scheduler, alarms, budget"]
    pre["scripts/preflight.sh"] --> sub["Submission"]
    ci --> pre
```

---

## 11. Well-Architected map (where each pillar lives)

| Pillar | Where in this architecture |
| --- | --- |
| Operational excellence | IaC in `template.yaml`; Powertools logs, metrics, traces; alarms, dashboard; `docs/runbook.md`; smoke ladder |
| Security | Least-privilege roles; private encrypted S3; presigned URLs; validation; CORS; data minimisation; LLM verifier (diagram 8) |
| Reliability | Timeouts and bounded retries; idempotent writes; DLQ; fallbacks (diagram 9) |
| Performance efficiency | Pre-generated audio, cached forecasts, static front end, async transcription |
| Cost optimisation | On-demand DynamoDB with TTL, S3 lifecycle, cached Polly and Bedrock, budget alarm |
| Sustainability | Serverless scale-to-zero, arm64 where Docker allows, caching, short retention |

Evidence with file paths is recorded in `docs/well-architected.md` (layer L11).

---

## 12. Key decisions (full ADRs in `docs/adr/`)

| Decision | Why |
| --- | --- |
| Single DynamoDB table | Few access patterns, simple IAM, cheap on-demand |
| Deterministic engine, LLM only phrases | Explainable and safe; the verifier rejects invented actions or numbers |
| Static export on Amplify | No SSR cost or cold start; the browser talks only to the API |
| Presigned POST and GET | Browser never holds AWS credentials; size and type limits enforced by S3 |
| Async Transcribe (start, poll) | Avoids API Gateway's 30 s HTTP API limit |
| Replay mode, always labelled | Guarantees a demo of a HIGH night without faking live data |
| Region chosen by an ADR | Polly Kajal neural, Transcribe hi-IN and the Bedrock model must all exist there (ap-south-1 is listed for Polly neural voices) |

---

## 13. API routes (must match `docs/openapi.json`; checked by `scripts/verify_rules.py`)

| Route | Layer | Purpose |
| --- | --- | --- |
| `GET /health` | L1 | Liveness and version |
| `POST /households`, `GET /households/{id}` | L5 | Create and read a profile |
| `GET /tonight/{id}` | L5 | Tonight's explained assessment |
| `GET /scenarios` | L9 | List recorded replay nights |
| `POST /calls/{id}/run` | L6 | Generate the simulated call and Polly audio |
| `POST /actions/{id}/{action_id}/confirm` | L8 | Mark an action done or skipped |
| `GET /groups/{group}/overview`, `POST /groups/{group}/refresh` | W2 | Extension-officer view |
| `POST /questions/{id}` | W3 | Text or quick question |
| `POST /voice/{id}/uploads`, `POST /voice/{id}/questions`, `GET /voice/jobs/{job_id}` | W4 | Spoken question flow |
