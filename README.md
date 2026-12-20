# Hoarfrost

**Tonight's cold, handled before dusk.**

Hoarfrost is a cold-night action agent for farming households in India. At 4 PM it tells a household, in Hindi voice, exactly what to do before dark, then records whether it was done. Built for the WeMakeDevs x AWS **Winter Hacks** (Bharat Builds Tour), 17–20 Dec 2026.

| | |
| --- | --- |
| Live app | TODO(L12): Amplify URL |
| Demo video (under 3 min) | TODO(L12): video link |
| Build story | TODO(L12): AWS Builder Center post |
| CI | TODO(L12): badge |

> **Honest scope.** Hoarfrost estimates frost risk with a transparent rule-based heuristic. It is **not** a validated agronomic model, has not been field-tested, and its thresholds are starting values pending review by an agriculture advisory. Replay nights are always labelled as replays.

---

## The problem

Cold-wave warnings say "it will be cold". They do not say that on a clear, calm night the ground can freeze even when the forecast reads a few degrees above zero, or what to do about it tonight for *this* field, *these* calves and *this* family. The farmer receives a warning and still loses the crop.

Two sourced statistics (to be added before submission):
- Cold-wave and carbon-monoxide harm: an AIIMS Delhi retrospective of fatal CO poisoning found 90% of incidents in Nov to Feb ([PMC5848400](https://pmc.ncbi.nlm.nih.gov/articles/PMC5848400/)).
- No clean national frost crop-loss figure was found; we state the problem qualitatively rather than invent one. Radiation frost occurs on clear, calm nights ([FAO frost protection manual](https://www.fao.org/4/y7223e/y7223e00.htm)).

## Who it is for

**Ramesh**, a potato farmer with two calves and a family that sleeps near a charcoal heater. He answers phone calls but does not open apps.

## What it does

1. **Computes** tonight's ground-frost risk from the forecast (cloud cover, wind, temperature, dew point).
2. **Calls** at 4 PM with ranked actions in Hindi voice (light irrigation, cover seedlings; plus calf cold-stress and charcoal-heater safety nudges).
3. **Explains** itself: the numbers behind every alert appear next to the audio, with Hindi and English transcripts.
4. **Answers** questions by quick buttons, typing, or Hindi speech.
5. **Closes the loop**: Ramesh marks each action done or skipped; the log records it.
6. **Reuses one engine** for livestock cold stress (shed actions) and an 8 PM heater-safety nudge.

Status of each feature (updated in layer L12 from the real build):

| Feature | Status |
| --- | --- |
| Frost risk engine, advice, Hindi call copy | TODO(L12) |
| Voice calls with Polly, cached | TODO(L12) |
| Accessible web app | TODO(L12) |
| Action confirmation | TODO(L12) |
| Labelled replay mode | TODO(L12) |
| Livestock and heater modules | TODO(L12) |
| Questions by text and by Hindi speech | TODO(L12) |
| Scheduled 4 PM and 8 PM runs | TODO(L12) |
| Verified Bedrock phrasing | TODO(L12) |

---

## Positioning

- IMD already issues regional ground-frost and cold-wave warnings. Hoarfrost complements them with household-specific, explained, voice-first, closed-loop delivery. We have **not** benchmarked against IMD.
- IMD cold-wave criteria differ by region; for the plains one criterion is a minimum at or below 10 °C, and an actual minimum at or below 4 °C counts as a cold wave. TODO(L12): link the IMD and NDMA sources.
- The 4 PM "call" is a **simulated call inside the web app**, not real telephony.
- Risk comes from a transparent rule-based heuristic over the forecast, not a trained model. If calibration (W1) is built, it is against a modelled surface-temperature proxy and caveated as such.

---

## How it works

Built-system diagrams (system context, hexagonal layers, judge path, DynamoDB single table, risk engine & module registry, security & graceful degradation) are maintained in [`ARCHITECTURE.md`](ARCHITECTURE.md) and published in the web app at **/architecture/** (Amplify H2 URL pending; verified in local static build and Playwright). Unbuilt wow layers are listed under Roadmap in [`ARCHITECTURE.md`](ARCHITECTURE.md). Overview:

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

Lambda is drawn as one box. In code it is one package deployed as two functions (API and scheduled), each with its own least-privilege role. Dashed boxes are optional wow layers; only built ones stay in the final diagram.

### The risk model (a heuristic, stated openly)

```
delta_rad = 3.0 × (1 − cloud/100) × max(0, 1 − wind/4)      cloud in %, wind in m/s
t_ground  = t_2m − delta_rad                                 degrees Celsius
HIGH   if t_ground ≤ threshold
WATCH  if t_ground ≤ threshold + 1.5
LOW    otherwise
```

- Night window 22:00 to 07:00 IST; the worst hour decides.
- Fewer than 6 usable hours returns `insufficient_data` instead of a guess.
- If the margin to the threshold is under 1.0 °C, the call says it is uncertain and promises a 10 PM re-check.
- Crop thresholds, livestock and heater triggers live in `backend/config/thresholds.json`, flagged `reviewed: false` until checked against a KVK or agriculture-university advisory. TODO(L12): update review status.

---

## AWS services

| Service | Job |
| --- | --- |
| Amplify Hosting | Serves the static Next.js web app |
| API Gateway (HTTP API) | Routes browser requests to Lambda with throttling and CORS |
| Lambda (Python 3.12) | Risk engine, advice, call composition, API handlers, scheduled runs |
| AWS Lambda Powertools | Structured logging, tracing, metrics, event routing (AWS open source) |
| EventBridge Scheduler | Fires the 4 PM and 8 PM runs in IST |
| DynamoDB | Single table: households, assessments, calls, actions, jobs, caches |
| S3 | Audio cache, voice uploads, transcripts (all short-lived, private) |
| Polly | Hindi neural voice (Kajal) |
| Transcribe | Hindi speech to text |
| Bedrock | Optional phrasing of answers, verified against the deterministic facts |
| SQS | Dead-letter queue for failed scheduled runs |
| CloudWatch and X-Ray | Logs, metrics, alarms, dashboard, traces |

---

## Built to the six Well-Architected pillars

Full evidence with file references: [`docs/well-architected.md`](docs/well-architected.md). Status is filled in from the real audit (TODO(L12)).

| Pillar | What we did | Evidence |
| --- | --- | --- |
| Operational excellence | Everything in SAM; CI; structured logs, metrics, alarms, dashboard; runbook; preflight script | `template.yaml`, `docs/runbook.md`, `scripts/preflight.sh` |
| Security | Least-privilege IAM, private encrypted S3, presigned POST with size limits, validated inputs, no secrets, data minimisation, security headers, prompt-injection defences | `docs/threat-model.md` |
| Reliability | Timeouts, bounded retries, cache fallbacks, idempotent writes, DLQ, graceful degradation table | `docs/well-architected.md` |
| Performance efficiency | Pre-generated audio, cached forecasts, static front end, async transcription | TODO(L12): measured numbers |
| Cost optimisation | On-demand DynamoDB, TTLs, S3 lifecycle, content-hash caches, budget alarm | `docs/architecture.md` cost table |
| Sustainability | Serverless scale-to-zero, Graviton where the build allows, caching, short retention | `docs/well-architected.md` |

### Accessibility

Targets WCAG 2.2 AA: every audio has Hindi and English transcripts, risk is shown as text and icon (not colour alone), full keyboard use, 44 px targets, 200 % zoom, live-region status messages, reduced-motion support, Devanagari-capable font, tap-to-toggle recording. Automated axe checks run in CI. Results and known gaps: [`docs/accessibility.md`](docs/accessibility.md). TODO(L12): add Lighthouse result.

### Security and privacy

No login (a hackathon scope decision): household IDs are random UUIDs that act as capability tokens, which is a documented residual risk. Mitigations: no personal data beyond a first name and coarse location, throttling, short TTLs, and deletion of voice uploads and transcripts after use. See [`docs/threat-model.md`](docs/threat-model.md).

---

## API

| Method and path | Purpose |
| --- | --- |
| `GET /health` | Liveness and version |
| `POST /households` | Create a household profile; returns its id |
| `GET /households/{id}` | Read a profile |
| `GET /tonight/{id}?scenario=` | Tonight's assessment with numbers, advice, and data source |
| `POST /calls/{id}/run` | Generate the 4 PM or 8 PM call with Hindi audio |
| `POST /actions/{id}/{action_id}/confirm` | Mark an action done or skipped |
| `GET /scenarios` | List recorded replay nights |
| `GET /groups/{group}/overview` | Extension-officer overview: counts by level, at-risk list (W2, synthetic data, labelled) |
| `POST /groups/{group}/refresh` | Re-assess up to 50 households in a group (W2) |
| `POST /questions/{id}` | Ask by text or quick question |
| `POST /voice/{id}/uploads` | Get a presigned upload for a spoken question |
| `POST /voice/{id}/questions` | Start Hindi transcription of an upload |
| `GET /voice/jobs/{job_id}` | Poll for the spoken answer |

Every error uses `{"error": {"code", "message", "request_id"}}`. Every assessment includes `data_source` (`live`, `cache` or `replay`) and the inputs used.

---

## Run locally

```bash
git clone <repo-url> hoarfrost && cd hoarfrost
make install
make check                 # lint, types, tests, web checks
cd web && npm run dev      # http://localhost:3000, set NEXT_PUBLIC_API_BASE
```

TODO(L12): confirm these commands work word for word on a fresh clone.

## Deploy

```bash
sam validate --lint
sam build --use-container   # or `sam build` if you chose x86_64 (see docs/adr)
sam deploy --guided         # note the ApiUrl output
python scripts/seed.py      # creates the demo households
```

Connect the `web/` folder to Amplify Hosting (monorepo `appRoot: web`) and set `NEXT_PUBLIC_API_BASE` to the `ApiUrl`. Set a budget email in the stack parameters. No secrets are required.

---

## Repository layout

```
README.md  PROMPT.md  RULES.md  ARCHITECTURE.md   this page, layered build prompts, engineering rules, diagrams and decisions
template.yaml                        AWS SAM infrastructure
backend/src/hoarfrost/domain/        pure logic: risk, modules, advice, intents
backend/src/hoarfrost/adapters/      Open-Meteo, DynamoDB, Polly, Transcribe, Bedrock, fakes
backend/src/hoarfrost/handlers/      thin Lambda handlers
backend/config/                      thresholds.json, advice.json
web/                                 Next.js static app (includes the /architecture page)
scripts/                             seed, replay fetch, preflight, verify_rules, render_diagrams
docs/                                architecture, well-architected, threat model, runbook, ADRs
```

## How this was built

Hoarfrost was built brick by brick in core layers L0 to L10, optional wow layers W1 to W6, an in-app architecture page (A1), a hardening audit (L11) and a release pack (L12), one commit per layer, following [`PROMPT.md`](PROMPT.md) under the standing rules in [`RULES.md`](RULES.md). TODO(L12): state accurately which AI tools assisted and how, and confirm this matches the event's Rules page.

## Known limits

- Heuristic frost model; not validated against field data; thresholds unreviewed until noted otherwise.
- Hindi copy pending native-speaker review (TODO(L12): update).
- The 4 PM "call" is delivered in the web app as audio; real telephony (for example Amazon Connect IVR for feature phones) is roadmap.
- No login; capability-URL household ids.
- Demo flow starts in **Live mode** at the default cold demo location and switches to clearly labelled **replay mode** for a deterministic HIGH-risk night (the bundled `replay_sample_cold.json` fixture is labelled synthetic test data until a real historical Open-Meteo archive night is added via `scripts/fetch_replay.py`).
- TODO(L12): list anything else that remains.

## Roadmap

Amazon Connect IVR for feature phones; more Indian languages; district-level advisories from local KVKs; field validation of thresholds with agronomists; school-closure notice verification.

## Judging criteria map

| Criterion | Where to look |
| --- | --- |
| Idea and impact | The problem, the closed loop, the demo video |
| Built on AWS | Service table, `template.yaml`, Powertools, [`ARCHITECTURE.md`](ARCHITECTURE.md), live `/architecture` page |
| Design and usability | Live app, accessibility results |
| Execution | Live app, CI, tests, layered commits |
| Demo video | TODO(L12): link |

## License

MIT. See [`LICENSE`](LICENSE).

#   H o a r F r o s t 
 
 
