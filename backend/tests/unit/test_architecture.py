"""Architecture boundary tests enforcing RULES.md A-1 and A-8."""

from __future__ import annotations

import ast
from pathlib import Path

SRC_ROOT = Path(__file__).resolve().parents[2] / "src" / "hoarfrost"
DOMAIN_DIR = SRC_ROOT / "domain"

FORBIDDEN_DOMAIN_ROOTS = frozenset(
    {
        "boto3",
        "botocore",
        "httpx",
        "requests",
        "aiohttp",
        "urllib",
        "aws_lambda_powertools",
        "random",
        "time",
    }
)


def test_required_layout_directories_exist() -> None:
    for name in ("domain", "ports", "adapters", "i18n", "handlers", "prompts", "config"):
        assert (SRC_ROOT / name).is_dir(), f"Missing package directory: {SRC_ROOT / name}"


def test_domain_imports_are_pure() -> None:
    violations: list[str] = []
    for py_file in sorted(DOMAIN_DIR.rglob("*.py")):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".")[0]
                    if root in FORBIDDEN_DOMAIN_ROOTS:
                        violations.append(f"{py_file}: import {alias.name}")
            elif isinstance(node, ast.ImportFrom) and node.module:
                parts = node.module.split(".")
                if parts[0] in FORBIDDEN_DOMAIN_ROOTS:
                    violations.append(f"{py_file}: from {node.module} import ...")
                if "adapters" in parts or "handlers" in parts:
                    violations.append(f"{py_file}: inward-dependency breach: {node.module}")
    assert not violations, "Domain purity violations:\n" + "\n".join(violations)
