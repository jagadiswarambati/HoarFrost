"""Hoarfrost smoke ladder.

Later layers append steps (S1, S2, ...) and never remove or weaken earlier ones.
"""

from __future__ import annotations

import argparse
import time
from collections.abc import Callable
from dataclasses import dataclass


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


@register("S0", "ladder runs", requires_live=False)
def step_s0_ladder_runs(api_url: str | None) -> str:
    _ = api_url
    return "smoke ladder initialized"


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
