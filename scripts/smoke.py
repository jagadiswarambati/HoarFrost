"""Hoarfrost smoke ladder.

Later layers append steps (S1, S2, ...) and never remove or weaken earlier ones.
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

DEMO_PROFILE: dict[str, Any] = {
    "first_name": "Ramesh",
    "language": "hi-IN",
    "lat": 28.30,
    "lon": 74.96,
    "crops": ["sensitive"],
    "animals": ["calf"],
    "heater_type": "charcoal",
    "field_position": "low_lying",
}


@dataclass(frozen=True)
class SmokeStep:
    name: str
    description: str
    fn: Callable[[str | None], str]
    requires_live: bool = False


STEPS: list[SmokeStep] = []
_STATE: dict[str, str] = {}


def register(
    name: str, description: str, *, requires_live: bool = False
) -> Callable[[Callable[[str | None], str]], Callable[[str | None], str]]:
    """Register a smoke step in execution order."""

    def _decorator(fn: Callable[[str | None], str]) -> Callable[[str | None], str]:
        STEPS.append(
            SmokeStep(name=name, description=description, fn=fn, requires_live=requires_live)
        )
        return fn

    return _decorator


def _http_request(
    url: str,
    *,
    method: str = "GET",
    body: str | None = None,
    timeout: float = 15.0,
) -> tuple[int, dict[str, str], dict[str, Any]]:
    data = body.encode("utf-8") if body is not None else None
    headers_req = {"Accept": "application/json"}
    if data is not None:
        headers_req["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, method=method, headers=headers_req)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = resp.status
            headers = {k.lower(): v for k, v in resp.headers.items()}
            raw = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        status = exc.code
        headers = {k.lower(): v for k, v in exc.headers.items()}
        raw = exc.read().decode("utf-8")
    parsed = json.loads(raw) if raw else {}
    return status, headers, parsed


def _assert_error_model(body: dict[str, Any], label: str) -> None:
    if set(body.keys()) != {"error"}:
        raise AssertionError(f"{label}: expected error envelope, got keys {sorted(body.keys())}")
    err = body["error"]
    for key in ("code", "message", "request_id"):
        if not isinstance(err.get(key), str) or not err[key]:
            raise AssertionError(f"{label}: missing/empty error.{key}")


@register("S0", "ladder runs", requires_live=False)
def step_s0_ladder_runs(api_url: str | None) -> str:
    _ = api_url
    return "smoke ladder initialized"


@register("S1", "health endpoint", requires_live=True)
def step_s1_health(api_url: str | None) -> str:
    assert api_url is not None
    status, headers, body = _http_request(f"{api_url.rstrip('/')}/health", method="GET")
    if status != 200:
        raise AssertionError(f"expected 200, got {status}: {body}")
    for key in ("status", "version", "region"):
        if key not in body or not body[key]:
            raise AssertionError(f"missing/empty key '{key}' in {body}")
    if body["status"] != "ok":
        raise AssertionError(f"expected status='ok', got {body['status']!r}")
    has_req_id = bool(headers.get("apigw-requestid") or headers.get("x-request-id"))
    if not has_req_id:
        raise AssertionError(f"missing request id header in {sorted(headers.keys())}")
    return f"200 ok v{body['version']} region={body['region']}"


@register("S1b", "404 unknown route and 405 wrong method (E14)", requires_live=True)
def step_s1b_error_model(api_url: str | None) -> str:
    assert api_url is not None
    base = api_url.rstrip("/")

    status_404, _, body_404 = _http_request(f"{base}/__smoke_missing_route__", method="GET")
    if status_404 != 404:
        raise AssertionError(f"unknown route: expected 404, got {status_404}: {body_404}")
    _assert_error_model(body_404, "404")

    status_405, _, body_405 = _http_request(f"{base}/health", method="POST")
    if status_405 != 405:
        raise AssertionError(f"wrong method: expected 405, got {status_405}: {body_405}")
    _assert_error_model(body_405, "405")

    return "404 and 405 return error model"


@register("S2", "POST /households valid 201 and invalid 400s (E8, E13, E14)", requires_live=True)
def step_s2_create_household(api_url: str | None) -> str:
    assert api_url is not None
    base = api_url.rstrip("/")

    status, _, body = _http_request(
        f"{base}/households", method="POST", body=json.dumps(DEMO_PROFILE)
    )
    if status != 201 or "household_id" not in body:
        raise AssertionError(f"valid POST /households failed: {status} {body}")
    _STATE["household_id"] = str(body["household_id"])

    invalids = [
        ("empty", ""),
        ("wrong_type", json.dumps({**DEMO_PROFILE, "lat": "bad"})),
        ("extra_field", json.dumps({**DEMO_PROFILE, "extra": 1})),
        ("oversize", json.dumps({**DEMO_PROFILE, "first_name": "a"}) + (" " * 270_000)),
        ("outside_india", json.dumps({**DEMO_PROFILE, "lat": 50.0})),
        ("emoji_name", json.dumps({**DEMO_PROFILE, "first_name": "Ramesh 🌱"})),
        ("html_name", json.dumps({**DEMO_PROFILE, "first_name": "<script>x</script>"})),
    ]
    for label, payload in invalids:
        st, _, err_body = _http_request(f"{base}/households", method="POST", body=payload)
        if st != 400:
            raise AssertionError(f"{label}: expected 400, got {st}: {err_body}")
        _assert_error_model(err_body, f"S2:{label}")
    return f"201 created + {len(invalids)} invalid payloads rejected 400"


@register("S3", "GET /households/{id} 200, 404, 400 (E15)", requires_live=True)
def step_s3_get_household(api_url: str | None) -> str:
    assert api_url is not None
    base = api_url.rstrip("/")
    hh_id = _STATE.get("household_id")
    if not hh_id:
        st, _, created = _http_request(
            f"{base}/households", method="POST", body=json.dumps(DEMO_PROFILE)
        )
        if st != 201:
            raise AssertionError(f"helper create failed: {st} {created}")
        hh_id = str(created["household_id"])
        _STATE["household_id"] = hh_id

    st_ok, _, body_ok = _http_request(f"{base}/households/{hh_id}", method="GET")
    if st_ok != 200 or body_ok.get("household_id") != hh_id:
        raise AssertionError(f"GET valid household failed: {st_ok} {body_ok}")

    st_404, _, body_404 = _http_request(f"{base}/households/{uuid4()}", method="GET")
    if st_404 != 404:
        raise AssertionError(f"GET unknown household expected 404, got {st_404}: {body_404}")
    _assert_error_model(body_404, "S3:404")

    st_400, _, body_400 = _http_request(f"{base}/households/not-a-uuid", method="GET")
    if st_400 != 400:
        raise AssertionError(f"GET malformed id expected 400, got {st_400}: {body_400}")
    _assert_error_model(body_400, "S3:400")

    return "200 ok, 404 unknown, 400 malformed"


@register("S4", "GET /tonight/{id} live/cache assessment", requires_live=True)
def step_s4_tonight(api_url: str | None) -> str:
    assert api_url is not None
    base = api_url.rstrip("/")
    hh_id = _STATE.get("household_id")
    if not hh_id:
        st, _, created = _http_request(
            f"{base}/households", method="POST", body=json.dumps(DEMO_PROFILE)
        )
        if st != 201:
            raise AssertionError(f"helper create failed: {st} {created}")
        hh_id = str(created["household_id"])
        _STATE["household_id"] = hh_id

    st, _, body = _http_request(f"{base}/tonight/{hh_id}", method="GET")
    if st != 200:
        raise AssertionError(f"GET /tonight failed: {st} {body}")
    if body.get("data_source") not in {"live", "cache"}:
        raise AssertionError(f"unexpected data_source: {body.get('data_source')!r}")
    assessment = body.get("assessment") or {}
    if "level" not in assessment:
        raise AssertionError(f"missing assessment.level in {body}")
    return f"200 source={body['data_source']} level={assessment['level']}"


@register("S5", "POST /calls/{id}/run Devanagari, idempotent, audio URL", requires_live=True)
def step_s5_run_call(api_url: str | None) -> str:
    assert api_url is not None
    base = api_url.rstrip("/")
    hh_id = _STATE.get("household_id")
    if not hh_id:
        st, _, created = _http_request(
            f"{base}/households", method="POST", body=json.dumps(DEMO_PROFILE)
        )
        if st != 201:
            raise AssertionError(f"helper create failed: {st} {created}")
        hh_id = str(created["household_id"])
        _STATE["household_id"] = hh_id

    payload = json.dumps({"kind": "4pm"})
    st1, _, call1 = _http_request(f"{base}/calls/{hh_id}/run", method="POST", body=payload)
    if st1 != 200:
        raise AssertionError(f"first call run failed: {st1} {call1}")
    text_hi = str(call1.get("text_hi") or "")
    text_en = str(call1.get("text_en") or "")
    if not any("\u0900" <= ch <= "\u097f" for ch in text_hi):
        raise AssertionError(f"text_hi missing Devanagari: {text_hi!r}")
    if not text_en.strip():
        raise AssertionError("text_en is empty")
    if call1.get("simulated") is not True:
        raise AssertionError(f"expected simulated=True, got {call1.get('simulated')!r}")
    audio_status = call1.get("audio_status")
    if audio_status not in {"ready", "unavailable"}:
        raise AssertionError(f"unexpected audio_status: {audio_status!r}")

    st2, _, call2 = _http_request(f"{base}/calls/{hh_id}/run", method="POST", body=payload)
    if st2 != 200:
        raise AssertionError(f"second call run failed: {st2} {call2}")
    if call2.get("call_id") != call1.get("call_id"):
        raise AssertionError(
            f"call run not idempotent: {call1.get('call_id')!r} != {call2.get('call_id')!r}"
        )

    if audio_status == "ready":
        audio_url = call1.get("audio_url")
        if not isinstance(audio_url, str) or not audio_url:
            raise AssertionError("audio_status is ready but audio_url is missing")
        req = urllib.request.Request(audio_url, method="GET")
        with urllib.request.urlopen(req, timeout=15.0) as resp:
            ctype = str(resp.headers.get("Content-Type", "")).lower()
            if resp.status != 200 or not ctype.startswith("audio/"):
                raise AssertionError(f"audio URL returned {resp.status} content-type={ctype!r}")

    return f"200 idempotent audio_status={audio_status}"


@register("S7", "action confirm state machine (200, repeat, 409, 404, summary)", requires_live=True)
def step_s7_action_confirm(api_url: str | None) -> str:
    assert api_url is not None
    base = api_url.rstrip("/")

    # Use Kufri/Shimla (31.10, 77.26) so live winter forecast produces real frost actions
    cold_profile = {**DEMO_PROFILE, "lat": 31.10, "lon": 77.26}
    st_a, _, hh_a_body = _http_request(
        f"{base}/households", method="POST", body=json.dumps(cold_profile)
    )
    if st_a != 201:
        raise AssertionError(f"S7 create household A failed: {st_a} {hh_a_body}")
    hh_a = str(hh_a_body["household_id"])

    st_b, _, hh_b_body = _http_request(
        f"{base}/households", method="POST", body=json.dumps(cold_profile)
    )
    if st_b != 201:
        raise AssertionError(f"S7 create household B failed: {st_b} {hh_b_body}")
    hh_b = str(hh_b_body["household_id"])

    st_call, _, call_body = _http_request(
        f"{base}/calls/{hh_a}/run", method="POST", body=json.dumps({"kind": "4pm"})
    )
    if st_call != 200:
        raise AssertionError(f"S7 call run failed: {st_call} {call_body}")
    actions = call_body.get("actions") or []
    if not actions:
        raise AssertionError(f"S7 expected at least 1 action on cold profile, got: {call_body}")
    action_id = str(actions[0]["action_id"])

    # 1. Confirm done -> 200
    s1, _, b1 = _http_request(
        f"{base}/actions/{hh_a}/{action_id}/confirm",
        method="POST",
        body=json.dumps({"status": "done"}),
    )
    if s1 != 200 or b1.get("status") != "done" or b1["summary"]["done"] != 1:
        raise AssertionError(f"S7 done failed: {s1} {b1}")

    # 2. Repeat done -> 200 same state
    s2, _, b2 = _http_request(
        f"{base}/actions/{hh_a}/{action_id}/confirm",
        method="POST",
        body=json.dumps({"status": "done"}),
    )
    if s2 != 200 or b2.get("status") != "done" or b2.get("changed") is not False:
        raise AssertionError(f"S7 repeat done failed: {s2} {b2}")

    # 3. Done -> skipped -> 409 invalid_transition
    s3, _, b3 = _http_request(
        f"{base}/actions/{hh_a}/{action_id}/confirm",
        method="POST",
        body=json.dumps({"status": "skipped"}),
    )
    if s3 != 409 or (b3.get("error") or {}).get("code") != "invalid_transition":
        raise AssertionError(f"S7 409 failed: {s3} {b3}")

    # 4. Unknown action id -> 404
    s4, _, b4 = _http_request(
        f"{base}/actions/{hh_a}/no_such_action/confirm",
        method="POST",
        body=json.dumps({"status": "done"}),
    )
    if s4 != 404:
        raise AssertionError(f"S7 unknown action expected 404, got {s4} {b4}")

    # 5. Another household's action id -> 404 (indistinguishable from unknown)
    s5, _, b5 = _http_request(
        f"{base}/actions/{hh_b}/{action_id}/confirm",
        method="POST",
        body=json.dumps({"status": "done"}),
    )
    if s5 != 404:
        raise AssertionError(f"S7 cross-household expected 404, got {s5} {b5}")

    return f"200/200/409/404/404 summary={b2['summary']['done']}/{b2['summary']['total']} done"


@register("S8", "scenarios list, replay HIGH, unknown 404, live unaffected", requires_live=True)
def step_s8_scenarios_and_replay(api_url: str | None) -> str:
    assert api_url is not None
    base = api_url.rstrip("/")

    st_list, _, list_body = _http_request(f"{base}/scenarios", method="GET")
    if st_list != 200:
        raise AssertionError(f"S8 GET /scenarios failed: {st_list} {list_body}")
    scenarios = list_body.get("scenarios") or []
    if not scenarios:
        raise AssertionError(f"S8 expected non-empty scenarios list, got {list_body}")
    scenario_id = str(scenarios[0]["id"])

    hh_id = _STATE.get("household_id")
    if not hh_id:
        st, _, created = _http_request(
            f"{base}/households", method="POST", body=json.dumps(DEMO_PROFILE)
        )
        if st != 201:
            raise AssertionError(f"S8 helper create failed: {st} {created}")
        hh_id = str(created["household_id"])
        _STATE["household_id"] = hh_id

    # Replay mode returns data_source="replay" and level HIGH
    st_rep, _, rep_body = _http_request(
        f"{base}/tonight/{hh_id}?scenario={scenario_id}", method="GET"
    )
    if st_rep != 200:
        raise AssertionError(f"S8 replay tonight failed: {st_rep} {rep_body}")
    if rep_body.get("data_source") != "replay":
        raise AssertionError(f"S8 expected data_source='replay', got {rep_body.get('data_source')}")
    rep_level = (rep_body.get("assessment") or {}).get("level")
    if rep_level != "HIGH":
        raise AssertionError(f"S8 expected replay level='HIGH', got {rep_level!r}")
    if (rep_body.get("scenario") or {}).get("id") != scenario_id:
        raise AssertionError(f"S8 missing scenario metadata: {rep_body.get('scenario')}")

    # Unknown scenario returns 404 with error model
    st_404, _, body_404 = _http_request(
        f"{base}/tonight/{hh_id}?scenario=no_such_scenario_l9", method="GET"
    )
    if st_404 != 404:
        raise AssertionError(f"S8 unknown scenario expected 404, got {st_404}: {body_404}")
    _assert_error_model(body_404, "S8:404")

    # Live mode still works without leaking replay state
    st_live, _, live_body = _http_request(f"{base}/tonight/{hh_id}", method="GET")
    if st_live != 200 or live_body.get("data_source") not in {"live", "cache"}:
        raise AssertionError(f"S8 live mode regressed: {st_live} {live_body}")
    if live_body.get("scenario") is not None:
        raise AssertionError(f"S8 replay leaked into live response: {live_body.get('scenario')}")

    return (
        f"scenarios={len(scenarios)} replay={scenario_id}/{rep_level} "
        f"unknown=404 live={live_body['data_source']}"
    )


@register("S9", "module registry: Ramesh 8pm, wheat-only, warm location", requires_live=True)
def step_s9_modules(api_url: str | None) -> str:
    assert api_url is not None
    base = api_url.rstrip("/")

    # 1. Ramesh in replay with kind 8pm -> frost, livestock, heater
    ramesh_hh = _STATE.get("household_id")
    if not ramesh_hh:
        st, _, created = _http_request(
            f"{base}/households", method="POST", body=json.dumps(DEMO_PROFILE)
        )
        if st != 201:
            raise AssertionError(f"S9 helper Ramesh create failed: {st} {created}")
        ramesh_hh = str(created["household_id"])
        _STATE["household_id"] = ramesh_hh

    st_r, _, r_body = _http_request(
        f"{base}/tonight/{ramesh_hh}?scenario=sample_cold&kind=8pm", method="GET"
    )
    if st_r != 200:
        raise AssertionError(f"S9 Ramesh 8pm replay failed: {st_r} {r_body}")
    r_mods = [str(m["name"]) for m in (r_body.get("modules") or [])]
    if r_mods != ["frost", "livestock", "heater"]:
        raise AssertionError(f"S9 expected frost/livestock/heater, got {r_mods}")

    # 2. Wheat-only household without animals or heater -> only frost
    wheat_profile = {
        **DEMO_PROFILE,
        "crops": ["moderate"],
        "animals": [],
        "heater_type": "none",
    }
    st_wc, _, wc_body = _http_request(
        f"{base}/households", method="POST", body=json.dumps(wheat_profile)
    )
    if st_wc != 201:
        raise AssertionError(f"S9 wheat create failed: {st_wc} {wc_body}")
    wheat_hh = str(wc_body["household_id"])

    st_wt, _, wt_body = _http_request(
        f"{base}/tonight/{wheat_hh}?scenario=sample_cold&kind=8pm", method="GET"
    )
    if st_wt != 200:
        raise AssertionError(f"S9 wheat tonight failed: {st_wt} {wt_body}")
    w_mods = [str(m["name"]) for m in (wt_body.get("modules") or [])]
    if w_mods != ["frost"]:
        raise AssertionError(f"S9 expected wheat-only ['frost'], got {w_mods}")

    # 3. Warm-location household (Kochi, KL) -> no cold risk and no modules
    warm_profile = {**DEMO_PROFILE, "lat": 9.93, "lon": 76.26}
    st_mc, _, mc_body = _http_request(
        f"{base}/households", method="POST", body=json.dumps(warm_profile)
    )
    if st_mc != 201:
        raise AssertionError(f"S9 warm create failed: {st_mc} {mc_body}")
    warm_hh = str(mc_body["household_id"])

    st_mt, _, mt_body = _http_request(f"{base}/tonight/{warm_hh}", method="GET")
    if st_mt != 200:
        raise AssertionError(f"S9 warm tonight failed: {st_mt} {mt_body}")
    warm_cold_risk = (mt_body.get("assessment") or {}).get("cold_risk")
    warm_mods = [str(m["name"]) for m in (mt_body.get("modules") or [])]
    if warm_cold_risk is not False or warm_mods:
        raise AssertionError(
            f"S9 warm location expected cold_risk=False and no modules, "
            f"got cold_risk={warm_cold_risk!r} modules={warm_mods}"
        )

    return f"ramesh={r_mods} wheat={w_mods} warm=0_modules"


@register("S15", "architecture SVGs and index.json match ARCHITECTURE.md (A1)", requires_live=False)
def step_s15_architecture_assets(api_url: str | None) -> str:
    _ = api_url
    import hashlib
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    arch_md = root / "ARCHITECTURE.md"
    index_path = root / "web" / "public" / "architecture" / "index.json"
    if not arch_md.is_file():
        raise AssertionError("ARCHITECTURE.md missing")
    if not index_path.is_file():
        raise AssertionError("web/public/architecture/index.json missing")
    idx = json.loads(index_path.read_text(encoding="utf-8"))
    expected = hashlib.sha256(arch_md.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    if idx.get("architecture_sha256") != expected:
        raise AssertionError("index.json hash does not match ARCHITECTURE.md")
    diagrams = idx.get("diagrams") or []
    if not diagrams:
        raise AssertionError("index.json contains no diagrams")
    for item in diagrams:
        svg = index_path.parent / str(item.get("file", ""))
        if not svg.is_file() or svg.stat().st_size == 0:
            raise AssertionError(f"missing or empty SVG: {svg}")
        if not item.get("summary") or not item.get("steps"):
            raise AssertionError(f"missing summary/steps for {item.get('file')}")
    return f"{len(diagrams)} SVGs + index.json hash match"


@register("S16", "hero background WebP slides exist with CREDITS.md (F1)", requires_live=False)
def step_s16_bg_assets(api_url: str | None) -> str:
    _ = api_url
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    bg_dir = root / "web" / "public" / "bg"
    manifest_path = root / "web" / "src" / "lib" / "bgManifest.json"
    if not (bg_dir / "CREDITS.md").is_file():
        raise AssertionError("web/public/bg/CREDITS.md missing")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    slides = manifest.get("slides") or []
    if len(slides) < 5:
        raise AssertionError(f"expected >=5 slides, got {len(slides)}")
    for slide in slides:
        for key in ("src1280", "src640"):
            rel = str(slide[key]).lstrip("/")
            asset = root / "web" / "public" / rel
            if not asset.is_file() or asset.stat().st_size == 0:
                raise AssertionError(f"missing slide asset: {asset}")
            if asset.stat().st_size > 200 * 1024:
                raise AssertionError(f"slide asset exceeds 200 KB: {asset}")
    return f"{len(slides)} slides (640w+1280w) credited and <= 200 KB"


@register("S17", "history returns 14 nights; days=0 and days=99 return 400", requires_live=True)
def step_s17_history(api_url: str | None) -> str:
    assert api_url is not None
    base = api_url.rstrip("/")
    hh_id = _STATE.get("household_id")
    if not hh_id:
        st, _, created = _http_request(
            f"{base}/households", method="POST", body=json.dumps(DEMO_PROFILE)
        )
        if st != 201:
            raise AssertionError(f"S17 helper create failed: {st} {created}")
        hh_id = str(created["household_id"])
        _STATE["household_id"] = hh_id

    st_ok, _, body_ok = _http_request(f"{base}/households/{hh_id}/history", method="GET")
    if st_ok != 200:
        raise AssertionError(f"S17 GET history expected 200, got {st_ok}: {body_ok}")
    nights = body_ok.get("nights") or []
    if len(nights) != 14:
        raise AssertionError(f"S17 expected 14 nights, got {len(nights)}")
    if "not sensor readings" not in str(body_ok.get("note", "")).lower():
        raise AssertionError(f"S17 missing honesty note: {body_ok.get('note')!r}")
    summary = body_ok.get("summary") or {}
    for key in ("nights_at_risk", "coldest_night", "coldest_temp_c", "adherence_pct"):
        if key not in summary:
            raise AssertionError(f"S17 missing summary key {key!r}")

    for bad_days in ("0", "99"):
        st_bad, _, body_bad = _http_request(
            f"{base}/households/{hh_id}/history?days={bad_days}", method="GET"
        )
        if st_bad != 400:
            raise AssertionError(f"S17 days={bad_days} expected 400, got {st_bad}: {body_bad}")
        _assert_error_model(body_bad, f"S17:days={bad_days}")

    return f"14 nights, nights_at_risk={summary['nights_at_risk']}, days=0/99 -> 400"


@register(
    "S18",
    "advisor context + verify accepts canned good output and rejects bad output",
    requires_live=True,
)
def step_s18_advisor(api_url: str | None) -> str:
    assert api_url is not None
    base = api_url.rstrip("/")
    hh_id = _STATE.get("household_id")
    if not hh_id:
        st, _, created = _http_request(
            f"{base}/households", method="POST", body=json.dumps(DEMO_PROFILE)
        )
        if st != 201:
            raise AssertionError(f"S18 helper create failed: {st} {created}")
        hh_id = str(created["household_id"])
        _STATE["household_id"] = hh_id

    st_ctx, _, ctx = _http_request(
        f"{base}/advisor/context",
        method="POST",
        body=json.dumps(
            {
                "household_id": hh_id,
                "question": "Should I irrigate tonight?",
                "lang": "en",
            }
        ),
    )
    if st_ctx != 200 or not ctx.get("context_id") or not ctx.get("rules_answer"):
        raise AssertionError(f"S18 context failed: {st_ctx} {ctx}")

    allowed_ids = ctx.get("allowed_action_ids") or []
    good_payload = json.dumps(
        {
            "text": "Follow the night forecast guidance and check updates at 10 PM.",
            "used_action_ids": allowed_ids[:1],
            "numbers_used": [],
        }
    )
    st_ok, _, ok_body = _http_request(
        f"{base}/advisor/verify",
        method="POST",
        body=json.dumps(
            {
                "household_id": hh_id,
                "context_id": ctx["context_id"],
                "model_output": good_payload,
            }
        ),
    )
    if st_ok != 200 or ok_body.get("verified") is not True:
        raise AssertionError(f"S18 good verify failed: {st_ok} {ok_body}")

    bad_payload = json.dumps(
        {
            "text": "Apply 50 ml chemical dose tonight.",
            "used_action_ids": ["invented_action_xyz"],
            "numbers_used": [50],
        }
    )
    st_bad, _, bad_body = _http_request(
        f"{base}/advisor/verify",
        method="POST",
        body=json.dumps(
            {
                "household_id": hh_id,
                "context_id": ctx["context_id"],
                "model_output": bad_payload,
            }
        ),
    )
    if st_bad != 200 or bad_body.get("verified") is not False or not bad_body.get("fallback_text"):
        raise AssertionError(f"S18 bad verify failed: {st_bad} {bad_body}")

    return f"ctx ok, good=verified, bad=fallback({bad_body.get('reason')})"


@register(
    "S19",
    "suggestions for demo household return exposed/consider entries and KVK disclaimer",
    requires_live=True,
)
def step_s19_suggestions(api_url: str | None) -> str:
    assert api_url is not None
    base = api_url.rstrip("/")
    hh_id = _STATE.get("household_id")
    if not hh_id:
        st, _, created = _http_request(
            f"{base}/households", method="POST", body=json.dumps(DEMO_PROFILE)
        )
        if st != 201:
            raise AssertionError(f"S19 helper create failed: {st} {created}")
        hh_id = str(created["household_id"])
        _STATE["household_id"] = hh_id

    st_ok, _, body = _http_request(f"{base}/households/{hh_id}/suggestions", method="GET")
    if st_ok != 200:
        raise AssertionError(f"S19 expected 200, got {st_ok}: {body}")
    exposed = body.get("exposed") or []
    consider = body.get("consider") or []
    disclaimer = str(body.get("disclaimer") or "")
    if not exposed and not consider:
        raise AssertionError(f"S19 expected at least one entry: {body}")
    if "kvk" not in disclaimer.lower():
        raise AssertionError(f"S19 missing KVK disclaimer: {disclaimer!r}")
    return f"exposed={len(exposed)} consider={len(consider)} disclaimer ok"


@register(
    "S21",
    "analytics returns monthly rows (<=12) and rejects months=0/13 with 400",
    requires_live=True,
)
def step_s21_analytics(api_url: str | None) -> str:
    assert api_url is not None
    base = api_url.rstrip("/")
    hh_id = _STATE.get("household_id")
    if not hh_id:
        st, _, created = _http_request(
            f"{base}/households", method="POST", body=json.dumps(DEMO_PROFILE)
        )
        if st != 201:
            raise AssertionError(f"S21 helper create failed: {st} {created}")
        hh_id = str(created["household_id"])
        _STATE["household_id"] = hh_id

    st_ok, _, body = _http_request(f"{base}/households/{hh_id}/analytics?months=12", method="GET")
    if st_ok != 200:
        raise AssertionError(f"S21 expected 200, got {st_ok}: {body}")
    months = body.get("months") or []
    if body.get("data_source") != "recomputed":
        raise AssertionError(
            f"S21 expected data_source='recomputed', got {body.get('data_source')}"
        )
    if "not sensor readings" not in str(body.get("note", "")).lower():
        raise AssertionError(f"S21 missing honesty note: {body.get('note')!r}")
    if len(months) > 12:
        raise AssertionError(f"S21 expected <= 12 months, got {len(months)}")

    for bad in ("0", "13"):
        st_bad, _, body_bad = _http_request(
            f"{base}/households/{hh_id}/analytics?months={bad}", method="GET"
        )
        if st_bad != 400:
            raise AssertionError(f"S21 months={bad} expected 400, got {st_bad}: {body_bad}")
        _assert_error_model(body_bad, f"S21:months={bad}")

    return f"months={len(months)} high_12m={body['summary']['high_nights_12m']} months=0/13 -> 400"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the Hoarfrost smoke ladder.")
    parser.add_argument("--api", default=None, help="Base URL of the deployed HTTP API")
    parser.add_argument(
        "--only",
        action="append",
        default=[],
        help="Run only the named step(s), e.g. --only S0 (may be repeated or comma-separated)",
    )
    parser.add_argument(
        "--skip-live",
        action="store_true",
        help="Skip steps that require a live deployed API",
    )
    args = parser.parse_args(argv)

    wanted: set[str] = set()
    for item in args.only:
        for part in item.split(","):
            token = part.strip()
            if token:
                wanted.add(token)

    selected = [s for s in STEPS if not wanted or s.name in wanted]
    if wanted:
        known = {s.name for s in STEPS}
        unknown = sorted(wanted - known)
        if unknown:
            print(f"Unknown smoke step(s): {', '.join(unknown)}")
            return 2

    print(f"{'STEP':<6} {'STATUS':<6} {'TIME(ms)':>8}  DETAIL")
    print("-" * 64)

    failed = False
    for step in selected:
        if step.requires_live and (args.skip_live or not args.api):
            reason = "skipped (--skip-live)" if args.skip_live else "skipped (no --api URL)"
            print(f"{step.name:<6} {'SKIP':<6} {0.0:>8.1f}  {step.description}: {reason}")
            continue
        start = time.perf_counter()
        try:
            detail = step.fn(args.api)
            elapsed = (time.perf_counter() - start) * 1000.0
            print(f"{step.name:<6} {'PASS':<6} {elapsed:>8.1f}  {step.description}: {detail}")
        except Exception as exc:
            elapsed = (time.perf_counter() - start) * 1000.0
            print(f"{step.name:<6} {'FAIL':<6} {elapsed:>8.1f}  {step.description}: {exc}")
            failed = True

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
