# ruff: noqa: E501
"""Generate committed static SVGs and index.json for /architecture (A1, E36-E38)."""

from __future__ import annotations

import hashlib
import html
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARCH_MD = ROOT / "ARCHITECTURE.md"
OUT_DIR = ROOT / "web" / "public" / "architecture"


def _box(
    x: int,
    y: int,
    w: int,
    h: int,
    lines: list[str],
    *,
    fill: str = "#ffffff",
    stroke: str = "#0369a1",
    text_color: str = "#0f172a",
    rx: int = 10,
    font_size: int = 13,
) -> str:
    parts = [
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" '
        f'fill="{fill}" stroke="{stroke}" stroke-width="2" />'
    ]
    total_h = len(lines) * (font_size + 5)
    start_y = y + (h - total_h) // 2 + font_size
    for idx, line in enumerate(lines):
        weight = "700" if idx == 0 else "400"
        parts.append(
            f'<text x="{x + w // 2}" y="{start_y + idx * (font_size + 5)}" '
            f'text-anchor="middle" fill="{text_color}" font-family="system-ui, sans-serif" '
            f'font-size="{font_size}" font-weight="{weight}">{html.escape(line)}</text>'
        )
    return "\n  ".join(parts)


def _arrow(x1: int, y1: int, x2: int, y2: int, label: str = "", *, dashed: bool = False) -> str:
    dash = ' stroke-dasharray="6 4"' if dashed else ""
    out = (
        f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
        f'stroke="#334155" stroke-width="2"{dash} marker-end="url(#arrow)" />'
    )
    if label:
        mx = (x1 + x2) // 2
        my = (y1 + y2) // 2 - 6
        out += (
            f'\n  <text x="{mx}" y="{my}" text-anchor="middle" fill="#334155" '
            f'font-family="system-ui, sans-serif" font-size="11" font-weight="600">'
            f"{html.escape(label)}</text>"
        )
    return out


def _svg_wrap(title: str, width: int, height: int, body: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-label="{html.escape(title)}">
  <title>{html.escape(title)}</title>
  <defs>
    <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#334155" />
    </marker>
  </defs>
  <rect x="0" y="0" width="{width}" height="{height}" fill="#f8fafc" rx="12" />
  {body}
</svg>
"""


def _build_diagrams() -> list[dict[str, object]]:
    svg_01 = _svg_wrap(
        "System context (built system)",
        920,
        420,
        "\n  ".join(
            [
                '<rect x="290" y="25" width="440" height="350" rx="14" fill="#e0f2fe" stroke="#0284c7" stroke-width="2" stroke-dasharray="8 4" />',
                '<text x="310" y="50" fill="#0c4a6e" font-family="system-ui, sans-serif" font-size="13" font-weight="700">AWS account (ap-south-1)</text>',
                _box(
                    25,
                    165,
                    150,
                    68,
                    ["Household", "phone browser"],
                    fill="#ffffff",
                    stroke="#0f172a",
                ),
                _box(
                    195,
                    55,
                    160,
                    68,
                    ["Next.js export", "(Amplify H2 pending)"],
                    fill="#f1f5f9",
                    stroke="#475569",
                ),
                _box(
                    320,
                    165,
                    155,
                    68,
                    ["API Gateway", "HTTP API (CORS)"],
                    fill="#ffffff",
                    stroke="#0369a1",
                ),
                _box(
                    515,
                    165,
                    185,
                    68,
                    ["Lambda ApiFunction", "Python 3.12, x86_64"],
                    fill="#ffffff",
                    stroke="#0369a1",
                ),
                _box(
                    320,
                    275,
                    155,
                    64,
                    ["DynamoDB", "Single table + TTL"],
                    fill="#fefce8",
                    stroke="#b45309",
                ),
                _box(
                    515,
                    275,
                    185,
                    64,
                    ["S3 private bucket", "audio/* cache"],
                    fill="#fefce8",
                    stroke="#b45309",
                ),
                _box(
                    515,
                    70,
                    185,
                    62,
                    ["Amazon Polly", "Kajal hi-IN neural"],
                    fill="#f0fdf4",
                    stroke="#15803d",
                ),
                _box(
                    760,
                    165,
                    140,
                    68,
                    ["Open-Meteo", "3 s timeout"],
                    fill="#ffffff",
                    stroke="#475569",
                ),
                _box(
                    760,
                    275,
                    140,
                    64,
                    ["CloudWatch", "Logs/Metrics/X-Ray"],
                    fill="#f1f5f9",
                    stroke="#475569",
                ),
                _box(
                    760,
                    70,
                    140,
                    62,
                    ["AWS Budgets", "USD 5 at 80%"],
                    fill="#fdf4ff",
                    stroke="#86198f",
                ),
                _arrow(100, 165, 235, 123, "HTTPS"),
                _arrow(275, 123, 355, 165, "JSON"),
                _arrow(475, 199, 515, 199),
                _arrow(560, 233, 445, 275, "R/W"),
                _arrow(607, 233, 607, 275, "put/sign"),
                _arrow(607, 165, 607, 132, "MP3"),
                _arrow(700, 199, 760, 199, "12h cache"),
                _arrow(700, 220, 760, 290, "telemetry"),
                _arrow(175, 215, 515, 315, "presigned GET audio", dashed=True),
            ]
        ),
    )

    svg_02 = _svg_wrap(
        "Layered code architecture (hexagonal)",
        880,
        330,
        "\n  ".join(
            [
                _box(
                    30,
                    35,
                    180,
                    250,
                    ["handlers/", "api.py", "parse, validate,", "call domain,", "format response"],
                    fill="#e0f2fe",
                    stroke="#0369a1",
                ),
                _box(
                    250,
                    35,
                    220,
                    250,
                    [
                        "domain/ (PURE)",
                        "models, timeutil, config",
                        "risk.py (heuristic)",
                        "modules.py (registry)",
                        "advice, actions, households",
                    ],
                    fill="#f0fdf4",
                    stroke="#15803d",
                ),
                _box(
                    510,
                    35,
                    150,
                    250,
                    ["ports/", "WeatherProvider", "WeatherCache", "Store", "Synthesizer, Clock"],
                    fill="#fefce8",
                    stroke="#b45309",
                ),
                _box(
                    700,
                    35,
                    155,
                    250,
                    [
                        "adapters/",
                        "open_meteo.py",
                        "caching, replay",
                        "dynamo_store.py",
                        "polly, audio_cache",
                    ],
                    fill="#fdf4ff",
                    stroke="#86198f",
                ),
                _arrow(210, 160, 250, 160),
                _arrow(470, 160, 510, 160),
                _arrow(700, 160, 660, 160, "implements", dashed=True),
            ]
        ),
    )

    svg_03 = _svg_wrap(
        "Main flow: judge path (Try the demo)",
        940,
        340,
        "\n  ".join(
            [
                _box(20, 40, 145, 62, ["1. Home /", "Click Try the demo"]),
                _box(195, 40, 175, 62, ["2. POST /households", "Ramesh profile (14d)"]),
                _box(400, 40, 160, 62, ["3. /tonight/?hh=id", "GET /tonight/{id}"]),
                _box(590, 40, 155, 62, ["4. Data mode", "live / cache / replay"]),
                _box(775, 40, 145, 62, ["5. Risk + modules", "frost/calf/heater"]),
                _box(775, 175, 145, 68, ["6. Numbers table", "+ ModuleCard list"]),
                _box(570, 175, 175, 68, ["7. POST /calls/run", "Polly MP3 + S3 key"]),
                _box(360, 175, 180, 68, ["8. Audio + transcript", "Hindi & English"]),
                _box(140, 175, 190, 68, ["9. Action confirm", "Done / Skip (200/409)"]),
                _arrow(165, 71, 195, 71),
                _arrow(370, 71, 400, 71),
                _arrow(560, 71, 590, 71),
                _arrow(745, 71, 775, 71),
                _arrow(847, 102, 847, 175),
                _arrow(775, 209, 745, 209),
                _arrow(570, 209, 540, 209),
                _arrow(360, 209, 330, 209),
                _box(
                    20,
                    275,
                    900,
                    40,
                    [
                        "Honesty: heuristic notice on / and /tonight/, simulated-call label, replay banner when replay mode active."
                    ],
                    fill="#e0f2fe",
                    stroke="#0284c7",
                    font_size=12,
                ),
            ]
        ),
    )

    svg_04 = _svg_wrap(
        "DynamoDB single-table data model",
        900,
        360,
        "\n  ".join(
            [
                _box(
                    30,
                    35,
                    260,
                    82,
                    ["HOUSEHOLD", "PK: HH#uuid4 | SK: PROFILE", "TTL: 14 days (checked on read)"],
                    fill="#fefce8",
                    stroke="#b45309",
                ),
                _box(
                    320,
                    35,
                    260,
                    82,
                    ["INDEX_HOUSEHOLDS", "PK: INDEX#HOUSEHOLDS", "SK: HH#uuid4 | TTL: 14 days"],
                    fill="#f1f5f9",
                    stroke="#475569",
                ),
                _box(
                    610,
                    35,
                    260,
                    82,
                    ["FORECAST_CACHE", "PK: CACHE#lat,lon", "SK: FORECAST#anchor | TTL: 12 h"],
                    fill="#e0f2fe",
                    stroke="#0369a1",
                ),
                _box(
                    30,
                    145,
                    260,
                    82,
                    ["ASSESSMENT", "PK: HH#uuid4", "SK: ASSESS#anchor#kind | 7 d"],
                    fill="#ffffff",
                    stroke="#0369a1",
                ),
                _box(
                    320,
                    145,
                    260,
                    82,
                    [
                        "CALL",
                        "PK: HH#uuid4 | SK: CALL#anchor#kind",
                        "audio_key only (never URL) | 7 d",
                    ],
                    fill="#f0fdf4",
                    stroke="#15803d",
                ),
                _box(
                    610,
                    145,
                    260,
                    82,
                    [
                        "ACTION",
                        "PK: HH#uuid4 | SK: ACT#anchor#id",
                        "status: pending/done/skipped | 7 d",
                    ],
                    fill="#fdf4ff",
                    stroke="#86198f",
                ),
                _box(
                    320,
                    255,
                    260,
                    74,
                    ["COUNTER", "PK: HH#uuid4", "SK: COUNTER#yyyymmdd#name | 2 d"],
                    fill="#f1f5f9",
                    stroke="#475569",
                ),
                _arrow(290, 76, 320, 76),
                _arrow(160, 117, 160, 145),
                _arrow(240, 117, 380, 145),
                _arrow(580, 186, 610, 186),
                _arrow(260, 117, 450, 255, dashed=True),
            ]
        ),
    )

    svg_05 = _svg_wrap(
        "Risk engine and extensible module registry",
        920,
        330,
        "\n  ".join(
            [
                _box(20, 120, 175, 76, ["Night window", "22:00-07:00 IST", "(9 hourly slots)"]),
                _box(225, 120, 155, 76, ["Usable >= 6?", "No -> INSUFFICIENT", "(0 modules)"]),
                _box(410, 120, 165, 76, ["Warm night?", "min t2m > T + 6 C", "Yes -> silence all"]),
                _box(
                    610,
                    30,
                    285,
                    72,
                    [
                        "frost rule",
                        "t_ground = t2m - delta_rad - site",
                        "HIGH <= T | WATCH <= T+1.5 | LOW",
                    ],
                    fill="#fef2f2",
                    stroke="#b91c1c",
                ),
                _box(
                    610,
                    124,
                    285,
                    72,
                    [
                        "livestock rule",
                        "calf in profile AND min t2m <= 7 C",
                        "shelter, dry bedding, warm water",
                    ],
                    fill="#fffbeb",
                    stroke="#b45309",
                ),
                _box(
                    610,
                    218,
                    285,
                    72,
                    [
                        "heater rule (8pm only)",
                        "charcoal/coal/wood AND min t2m <= 10 C",
                        "ventilation safety reminder",
                    ],
                    fill="#f0fdf4",
                    stroke="#15803d",
                ),
                _arrow(195, 158, 225, 158),
                _arrow(380, 158, 410, 158),
                _arrow(575, 145, 610, 66),
                _arrow(575, 158, 610, 160),
                _arrow(575, 171, 610, 254),
            ]
        ),
    )

    svg_06 = _svg_wrap(
        "Security controls and graceful degradation",
        920,
        310,
        "\n  ".join(
            [
                _box(
                    25,
                    35,
                    240,
                    220,
                    [
                        "Edge & validation",
                        "CORS: AllowedOrigin only",
                        "API GW: 10 rps / burst 20",
                        "Pydantic strict validation",
                        "256 KB cap, India lat/lon",
                        "UUID4 capability IDs",
                    ],
                    fill="#e0f2fe",
                    stroke="#0369a1",
                ),
                _box(
                    305,
                    35,
                    300,
                    220,
                    [
                        "Graceful degradation",
                        "Open-Meteo down -> cache <12 h",
                        "  else INSUFFICIENT_DATA (200)",
                        "Polly down -> text + unavailable",
                        "Unknown scenario -> 404 (no live)",
                        "Action reversal -> 409 atomic",
                    ],
                    fill="#fffbeb",
                    stroke="#b45309",
                ),
                _box(
                    645,
                    35,
                    250,
                    220,
                    [
                        "Storage hardening",
                        "Least-privilege IAM role",
                        "DynamoDB table ARN only",
                        "S3 Block Public Access",
                        "SSE-S3 + DenyNonTLS policy",
                        "Lifecycle 1d / 7d expiry",
                    ],
                    fill="#f0fdf4",
                    stroke="#15803d",
                ),
                _arrow(265, 145, 305, 145),
                _arrow(605, 145, 645, 145),
            ]
        ),
    )

    return [
        {
            "file": "01-system-context.svg",
            "title": "1. System context (built system)",
            "summary": "Shows the deployed AWS services in ap-south-1 and how the browser, API Gateway, Lambda, DynamoDB, S3, Polly, CloudWatch, AWS Budgets, and Open-Meteo interact.",
            "steps": [
                "The household phone browser loads the static Next.js export (Amplify Hosting H2 is pending).",
                "The browser sends JSON requests to Amazon API Gateway (HTTP API) with CORS and throttling.",
                "API Gateway invokes the single Python 3.12 x86_64 Lambda function (ApiFunction).",
                "ApiFunction reads and writes household profiles, assessments, calls, actions, counters, and forecast cache in one DynamoDB table with TTL.",
                "ApiFunction synthesizes Hindi neural speech via Amazon Polly (Kajal) and caches MP3 files in a private S3 bucket under audio/*.",
                "The browser plays audio directly from S3 via a short-lived (15 min) presigned GET URL.",
                "ApiFunction fetches live weather forecasts from Open-Meteo with a 3 s timeout and 12 h cache.",
                "Structured JSON logs, metrics, and X-Ray traces go to CloudWatch; AWS Budgets alerts at 80% of USD 5.",
            ],
            "svg": svg_01,
        },
        {
            "file": "02-layered-code.svg",
            "title": "2. Layered code architecture (hexagonal)",
            "summary": "Shows inward-pointing hexagonal dependencies keeping domain logic pure and isolated from AWS and HTTP adapters.",
            "steps": [
                "handlers/api.py parses requests, validates inputs, invokes domain code, and formats standard JSON responses.",
                "domain/ contains pure Python logic: models, timeutil, config, risk engine, module registry, advice selection, Hindi numbers, actions, and households.",
                "ports/ defines Protocol interfaces for WeatherProvider, WeatherCache, Store, Synthesizer, and Clock.",
                "adapters/ implements those protocols for Open-Meteo, replay fixtures, caching, DynamoDB, in-memory fakes, Polly, and S3.",
            ],
            "svg": svg_02,
        },
        {
            "file": "03-judge-path.svg",
            "title": "3. Main flow: the judge path (Try the demo)",
            "summary": "Traces the end-to-end flow from clicking Try the demo to playing the Hindi voice alert and confirming actions.",
            "steps": [
                "Open the home page (/) and click Try the demo.",
                "POST /households creates Ramesh's profile with a 14-day TTL.",
                "The browser navigates to /tonight/?hh=<id> and requests GET /tonight/{id}.",
                "The backend resolves data mode (live, cache, replay, or unavailable).",
                "The deterministic risk engine and module registry evaluate frost, livestock, and heater rules.",
                "The UI displays a shared numbers table and one ModuleCard per active module.",
                "Clicking Play evening voice alert calls POST /calls/{id}/run to generate or reuse cached Polly audio in S3.",
                "The UI renders the audio player alongside Hindi and English transcripts.",
                "Marking actions Done or Skip calls POST /actions/{id}/{action_id}/confirm idempotently.",
            ],
            "svg": svg_03,
        },
        {
            "file": "04-data-model.svg",
            "title": "4. DynamoDB single-table data model",
            "summary": "Shows all partition key, sort key, and TTL patterns stored in the single DynamoDB table.",
            "steps": [
                "HOUSEHOLD stores HH#uuid4 / PROFILE with a 14-day TTL.",
                "INDEX_HOUSEHOLDS tracks active households under INDEX#HOUSEHOLDS / HH#uuid4.",
                "FORECAST_CACHE stores weather windows under CACHE#lat,lon / FORECAST#anchor with a 12-hour TTL.",
                "ASSESSMENT stores per-night snapshots under HH#uuid4 / ASSESS#anchor#kind (7 days).",
                "CALL stores simulated call metadata and audio_key (never presigned URLs) under CALL#anchor#kind (7 days).",
                "ACTION stores action statuses (pending, done, skipped) under ACT#anchor#action_id (7 days).",
                "COUNTER tracks daily per-household rate caps under COUNTER#yyyymmdd#name (2 days).",
            ],
            "svg": svg_04,
        },
        {
            "file": "05-risk-and-modules.svg",
            "title": "5. Risk engine and extensible module registry",
            "summary": "Shows how the deterministic heuristic evaluates the 22:00-07:00 IST night window and activates frost, livestock, and heater modules.",
            "steps": [
                "Collect hourly forecast observations inside the 22:00-07:00 IST night window (9 slots).",
                "If fewer than 6 usable hours exist, return INSUFFICIENT_DATA with no active modules.",
                "If the night is warm (min t2m > threshold + 6 °C), set cold_risk false and silence all modules.",
                "Compute radiative cooling delta_rad and estimated ground temperature t_ground.",
                "Evaluate frost_rule for crop protection (HIGH, WATCH, or LOW).",
                "Evaluate livestock_rule when calves are present and min t2m <= 7 °C.",
                "Evaluate heater_rule for kind 8pm when a solid-fuel heater is present and min t2m <= 10 °C.",
            ],
            "svg": svg_05,
        },
        {
            "file": "06-security-degradation.svg",
            "title": "6. Security controls and graceful degradation",
            "summary": "Summarises edge validation, storage hardening, and failure-mode fallbacks.",
            "steps": [
                "Edge controls enforce CORS for AllowedOrigin, API Gateway throttling (10 rps / burst 20), strict Pydantic schemas, 256 KB body limit, and India bounding box.",
                "If Open-Meteo fails, fall back to cached forecast under 12 hours old or return INSUFFICIENT_DATA (HTTP 200).",
                "If Polly fails, return full Hindi and English transcripts with audio_status unavailable.",
                "Unknown replay scenarios return 404 and never fall back to live weather.",
                "Conflicting action status reversals return 409 invalid_transition via conditional DynamoDB writes.",
                "Storage uses least-privilege IAM, private S3 with Block Public Access, SSE, non-TLS denial, and 1-day/7-day lifecycle rules.",
            ],
            "svg": svg_06,
        },
    ]


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for stale in OUT_DIR.glob("*.svg"):
        stale.unlink()

    arch_bytes = ARCH_MD.read_bytes().replace(b"\r\n", b"\n")
    arch_sha256 = hashlib.sha256(arch_bytes).hexdigest()

    commit = "unknown"
    proc = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode == 0 and proc.stdout.strip():
        commit = proc.stdout.strip()

    raw_diagrams = _build_diagrams()
    index_items: list[dict[str, object]] = []
    for item in raw_diagrams:
        filename = str(item["file"])
        (OUT_DIR / filename).write_text(str(item["svg"]), encoding="utf-8")
        index_items.append(
            {
                "file": filename,
                "title": item["title"],
                "summary": item["summary"],
                "steps": item["steps"],
            }
        )

    index_payload = {
        "architecture_sha256": arch_sha256,
        "generated_at_commit": commit,
        "renderer": "static-svg (docs/adr/0007-architecture-diagram-rendering.md)",
        "diagrams": index_items,
    }
    (OUT_DIR / "index.json").write_text(
        json.dumps(index_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"Wrote {len(index_items)} SVGs and index.json (sha256={arch_sha256[:12]})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
