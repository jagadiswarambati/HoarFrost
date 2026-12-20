"""Cross-platform SAM Lambda builder targeting Python 3.12 on Linux x86_64."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC_PKG = HERE / "src" / "hoarfrost"
CONFIG_DIR = HERE / "config"
FIXTURES_DIR = HERE / "tests" / "fixtures"
REQUIREMENTS = HERE / "requirements.txt"


def main() -> int:
    if len(sys.argv) != 2:
        sys.stderr.write("Usage: build_lambda.py <artifacts_dir>\n")
        return 2

    artifacts_dir = Path(sys.argv[1]).resolve()
    artifacts_dir.mkdir(parents=True, exist_ok=True)

    dest_pkg = artifacts_dir / "hoarfrost"
    if dest_pkg.exists():
        shutil.rmtree(dest_pkg)
    shutil.copytree(
        SRC_PKG,
        dest_pkg,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"),
    )

    dest_cfg = artifacts_dir / "config"
    if dest_cfg.exists():
        shutil.rmtree(dest_cfg)
    if CONFIG_DIR.is_dir():
        shutil.copytree(CONFIG_DIR, dest_cfg)

    dest_fixtures = artifacts_dir / "fixtures"
    if dest_fixtures.exists():
        shutil.rmtree(dest_fixtures)
    if FIXTURES_DIR.is_dir():
        replay_files = sorted(FIXTURES_DIR.glob("replay_*.json"))
        if replay_files:
            dest_fixtures.mkdir(parents=True, exist_ok=True)
            for replay_file in replay_files:
                shutil.copy2(replay_file, dest_fixtures / replay_file.name)

    cmd = [
        sys.executable,
        "-m",
        "pip",
        "install",
        "--no-cache-dir",
        "--platform",
        "manylinux2014_x86_64",
        "--implementation",
        "cp",
        "--python-version",
        "3.12",
        "--only-binary=:all:",
        "--upgrade",
        "--target",
        str(artifacts_dir),
        "-r",
        str(REQUIREMENTS),
    ]
    subprocess.run(cmd, check=True)

    so_files = list((artifacts_dir / "pydantic_core").glob("_pydantic_core.cpython-312-*.so"))
    if not so_files:
        sys.stderr.write("Expected Linux cp312 pydantic_core .so wheel not found in artifacts.\n")
        return 1
    pyd_files = list(artifacts_dir.rglob("*.pyd"))
    if pyd_files:
        sys.stderr.write(f"Unexpected Windows .pyd binary in Lambda artifacts: {pyd_files}\n")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
