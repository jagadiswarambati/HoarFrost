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


@dataclass(frozen=True)
class SmokeStep:
    name: str
    description: str
    fn: Callable[[str | None], str]
    requires_live: bool = False


STEPS: list[SmokeStep] = []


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
    url: str, *, method: str = "GET", timeout: float = 10.0
) -> tuple[int, dict[str, str], dict[str, Any]]:
    req = urllib.request.Request(url, method=method, headers={"Accept": "application/json"})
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
