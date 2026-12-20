"""Generate web/src/lib/buildMeta.json from repository metadata (no hand-typed counts)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "web" / "src" / "lib" / "buildMeta.json"


def _git_short_sha() -> str:
    proc = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.stdout.strip() if proc.returncode == 0 else "dev"


def _count_files(base: Path, pattern: str) -> int:
    return sum(1 for _ in base.rglob(pattern)) if base.is_dir() else 0


def _route_count() -> int:
    spec = ROOT / "docs" / "openapi.json"
    if not spec.is_file():
        return 0
    data = json.loads(spec.read_text(encoding="utf-8"))
    return len(data.get("paths") or {})


def main() -> int:
    meta = {
        "commit": _git_short_sha(),
        "apiRoutes": _route_count(),
        "backendTestFiles": _count_files(ROOT / "backend" / "tests", "test_*.py"),
        "webTestFiles": _count_files(ROOT / "web" / "src", "*.test.ts*"),
        "domainModules": _count_files(ROOT / "backend" / "src" / "hoarfrost" / "domain", "*.py"),
        "adrCount": _count_files(ROOT / "docs" / "adr", "0*.md"),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {OUT.relative_to(ROOT)}: {meta}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
