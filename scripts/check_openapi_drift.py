"""Verify OpenAPI and TypeScript API types are deterministic and in sync with source.

Unlike `git diff --exit-code` alone, this check distinguishes intentional uncommitted
regenerations (PASS) from stale, hand-edited, or nondeterministic outputs (FAIL) without
modifying working-tree files.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OPENAPI_PATH = ROOT / "docs" / "openapi.json"
TS_SCHEMA_PATH = ROOT / "web" / "src" / "api" / "schema.d.ts"
OPENAPI_TS_BIN = (
    ROOT
    / "web"
    / "node_modules"
    / ".bin"
    / ("openapi-typescript.cmd" if os.name == "nt" else "openapi-typescript")
)


def _normalize_newlines(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n")


def _run_openapi(out_path: Path) -> bytes:
    subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "export_openapi.py"), "--out", str(out_path)],
        cwd=ROOT,
        check=True,
    )
    return _normalize_newlines(out_path.read_bytes())


def _run_ts(spec_path: Path, out_path: Path) -> bytes:
    subprocess.run(
        [str(OPENAPI_TS_BIN), str(spec_path), "-o", str(out_path)],
        cwd=ROOT / "web",
        check=True,
        stdout=subprocess.DEVNULL,
    )
    return _normalize_newlines(out_path.read_bytes())


def main() -> int:
    if not OPENAPI_PATH.is_file():
        print(f"[FAIL] Missing {OPENAPI_PATH.relative_to(ROOT)}; run make openapi")
        return 1
    if not TS_SCHEMA_PATH.is_file():
        print(f"[FAIL] Missing {TS_SCHEMA_PATH.relative_to(ROOT)}; run make openapi")
        return 1
    if not OPENAPI_TS_BIN.is_file():
        print(f"[FAIL] Missing openapi-typescript binary at {OPENAPI_TS_BIN}")
        return 1

    with tempfile.TemporaryDirectory(prefix="hoarfrost-openapi-") as tmp:
        tmp_dir = Path(tmp)
        spec_1 = _run_openapi(tmp_dir / "openapi_1.json")
        spec_2 = _run_openapi(tmp_dir / "openapi_2.json")
        if spec_1 != spec_2:
            print("[FAIL] export_openapi.py output is nondeterministic across runs")
            return 1
        current_spec = _normalize_newlines(OPENAPI_PATH.read_bytes())
        if spec_1 != current_spec:
            print("[FAIL] docs/openapi.json is out of date with backend routes; run make openapi")
            return 1

        ts_1 = _run_ts(tmp_dir / "openapi_1.json", tmp_dir / "schema_1.d.ts")
        ts_2 = _run_ts(tmp_dir / "openapi_1.json", tmp_dir / "schema_2.d.ts")
        if ts_1 != ts_2:
            print("[FAIL] openapi-typescript output is nondeterministic across runs")
            return 1
        current_ts = _normalize_newlines(TS_SCHEMA_PATH.read_bytes())
        if ts_1 != current_ts:
            print(
                "[FAIL] web/src/api/schema.d.ts is out of date with docs/openapi.json; "
                "run make openapi"
            )
            return 1

    print("[PASS] OpenAPI and TypeScript schemas are deterministic and match current source")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
