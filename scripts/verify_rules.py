"""Verify automatic RULES.md checks. Extended by later layers; exits non-zero on failure."""

from __future__ import annotations

import ast
import hashlib
import json
import re
import subprocess
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IST = timezone(timedelta(hours=5, minutes=30))
EVENT_START = datetime(2026, 12, 17, 8, 0, 0, tzinfo=IST)
EVENT_END = datetime(2026, 12, 20, 23, 59, 59, tzinfo=IST)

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

BANNED_README_PATTERNS = [
    (re.compile(r"\bcrops?\s+(were|are|have been)\s+saved\b", re.IGNORECASE), "claims crops saved"),
    (re.compile(r"\bfarmers?\s+tested\b", re.IGNORECASE), "claims farmers tested it"),
    (re.compile(r"\bproven\s+accuracy\b", re.IGNORECASE), "claims proven accuracy"),
    (re.compile(r"\breal\s+telephony\s+included\b", re.IGNORECASE), "claims real telephony"),
    (re.compile(r"\bguaranteed\s+frost\b", re.IGNORECASE), "claims guaranteed frost prediction"),
]


@dataclass(frozen=True)
class CheckResult:
    name: str
    status: str  # PASS, FAIL, SKIP
    detail: str


def check_root_documents() -> CheckResult:
    required = ("README.md", "PROMPT.md", "RULES.md", "ARCHITECTURE.md")
    missing = [name for name in required if not (ROOT / name).is_file()]
    if missing:
        return CheckResult("D-1 root documents", "FAIL", f"Missing: {', '.join(missing)}")
    return CheckResult("D-1 root documents", "PASS", "All 4 root documents exist")


def check_code_layout() -> CheckResult:
    pkg = ROOT / "backend" / "src" / "hoarfrost"
    required_dirs = (
        pkg / "domain",
        pkg / "ports",
        pkg / "adapters",
        pkg / "i18n",
        pkg / "handlers",
        pkg / "prompts",
        pkg / "config",
        ROOT / "backend" / "config",
    )
    missing = [str(p.relative_to(ROOT)) for p in required_dirs if not p.is_dir()]
    if missing:
        return CheckResult("A-8 code layout", "FAIL", f"Missing dirs: {', '.join(missing)}")
    return CheckResult("A-8 code layout", "PASS", "Required directories exist")


def check_domain_imports() -> CheckResult:
    domain_dir = ROOT / "backend" / "src" / "hoarfrost" / "domain"
    if not domain_dir.is_dir():
        return CheckResult("A-1 domain purity", "FAIL", "domain/ directory missing")
    violations: list[str] = []
    for py_file in sorted(domain_dir.rglob("*.py")):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.split(".")[0] in FORBIDDEN_DOMAIN_ROOTS:
                        violations.append(f"{py_file.name}: import {alias.name}")
            elif isinstance(node, ast.ImportFrom) and node.module:
                parts = node.module.split(".")
                if parts[0] in FORBIDDEN_DOMAIN_ROOTS or "adapters" in parts or "handlers" in parts:
                    violations.append(f"{py_file.name}: from {node.module}")
    if violations:
        return CheckResult("A-1 domain purity", "FAIL", "; ".join(violations))
    return CheckResult("A-1 domain purity", "PASS", "No forbidden imports in domain/")


def check_template_iam_wildcards() -> CheckResult:
    template = ROOT / "template.yaml"
    if not template.is_file():
        return CheckResult(
            "S-1 IAM wildcards", "SKIP", "template.yaml not present yet (added in L1)"
        )
    lines = template.read_text(encoding="utf-8").splitlines()
    violations: list[str] = []
    current_effect = "Allow"
    in_action = False
    in_resource = False
    for idx, raw in enumerate(lines, start=1):
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        code, _, comment = raw.partition("#")
        code_stripped = code.strip()
        effect_match = re.match(r"^(?:-\s+)?Effect\s*:\s*(\w+)", code_stripped)
        if effect_match:
            current_effect = effect_match.group(1)
            in_action = False
            in_resource = False
            continue
        if re.match(r"^Action\s*:", code_stripped):
            in_action = True
            in_resource = False
            val = code_stripped.split(":", 1)[1].strip().strip("\"'")
            if val == "*" and current_effect != "Deny":
                violations.append(f"L{idx}: Action '*' forbidden on {current_effect} statement")
            elif val.endswith(":*") and current_effect != "Deny":
                violations.append(f"L{idx}: Action '{val}' forbidden on {current_effect} statement")
            continue
        if re.match(r"^Resource\s*:", code_stripped):
            in_resource = True
            in_action = False
            val = code_stripped.split(":", 1)[1].strip().strip("\"'")
            if val == "*" and not comment.strip():
                violations.append(f"L{idx}: Resource '*' missing justifying comment")
            continue
        if not code_stripped.startswith("-"):
            in_action = False
            in_resource = False
            continue
        item = code_stripped[1:].strip().strip("\"'")
        if in_action and (item == "*" or item.endswith(":*")) and current_effect != "Deny":
            violations.append(f"L{idx}: Action '{item}' forbidden on {current_effect} statement")
        if in_resource and item == "*" and not comment.strip():
            violations.append(f"L{idx}: Resource list '*' missing justifying comment")
    if violations:
        return CheckResult("S-1 IAM wildcards", "FAIL", "; ".join(violations))
    return CheckResult("S-1 IAM wildcards", "PASS", "No unapproved IAM wildcards")


def check_prompt_roles() -> CheckResult:
    prompt_path = ROOT / "PROMPT.md"
    if not prompt_path.is_file():
        return CheckResult("L-7 prompt ROLE lines", "FAIL", "PROMPT.md missing")
    text = prompt_path.read_text(encoding="utf-8")
    sections = re.split(r"(?m)^###\s+", text)[1:]
    layer_sections = [s for s in sections if re.match(r"^(?:L\d+|W\d+|A\d+)\s+[—-]", s)]
    if not layer_sections:
        return CheckResult("L-7 prompt ROLE lines", "FAIL", "No layer sections found in PROMPT.md")
    missing_role: list[str] = []
    for sec in layer_sections:
        heading = sec.splitlines()[0].strip()
        if "ROLE:" not in sec:
            missing_role.append(heading)
    if missing_role:
        return CheckResult(
            "L-7 prompt ROLE lines",
            "FAIL",
            f"Missing ROLE: in {', '.join(missing_role)}",
        )
    return CheckResult(
        "L-7 prompt ROLE lines",
        "PASS",
        f"All {len(layer_sections)} layer sections contain ROLE:",
    )


def check_readme_banned_claims() -> CheckResult:
    readme = ROOT / "README.md"
    if not readme.is_file():
        return CheckResult("H-1 README claims", "FAIL", "README.md missing")
    text = readme.read_text(encoding="utf-8")
    hits = [label for pattern, label in BANNED_README_PATTERNS if pattern.search(text)]
    if hits:
        return CheckResult("H-1 README claims", "FAIL", f"Found: {', '.join(hits)}")
    return CheckResult("H-1 README claims", "PASS", "No banned claims detected")


def check_commit_timestamps() -> CheckResult:
    proc = subprocess.run(
        ["git", "log", "--format=%H %cI"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return CheckResult(
            "P-5 commit timestamps", "FAIL", f"git log failed: {proc.stderr.strip()}"
        )
    lines = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    if not lines:
        return CheckResult("P-5 commit timestamps", "SKIP", "No commits yet")
    bad: list[str] = []
    for line in lines:
        sha, iso_ts = line.split(" ", 1)
        ts = datetime.fromisoformat(iso_ts).astimezone(IST)
        if not (EVENT_START <= ts <= EVENT_END):
            bad.append(f"{sha[:7]} ({ts.isoformat()})")
    if bad:
        return CheckResult(
            "P-5 commit timestamps",
            "FAIL",
            f"Outside event window: {', '.join(bad)}",
        )
    return CheckResult(
        "P-5 commit timestamps",
        "PASS",
        f"{len(lines)} commit(s) within 17 Dec 08:00 to 20 Dec 23:59 IST",
    )


def _normalize_route_shape(path: str) -> str:
    return re.sub(r"\{[^}]+\}", "{param}", path)


def check_architecture_drift() -> CheckResult:
    """E36 / A-4: ensure ARCHITECTURE.md matches openapi.json, template.yaml, and SVGs."""
    arch_path = ROOT / "ARCHITECTURE.md"
    openapi_path = ROOT / "docs" / "openapi.json"
    template_path = ROOT / "template.yaml"
    index_path = ROOT / "web" / "public" / "architecture" / "index.json"

    if not arch_path.is_file():
        return CheckResult("A-4/E36 architecture drift", "FAIL", "ARCHITECTURE.md missing")
    arch_text = arch_path.read_text(encoding="utf-8")

    issues: list[str] = []

    # (a) Every route in docs/openapi.json must be named in ARCHITECTURE.md
    if openapi_path.is_file():
        spec = json.loads(openapi_path.read_text(encoding="utf-8"))
        arch_shapes = {
            _normalize_route_shape(m.group(0))
            for m in re.finditer(r"/[a-zA-Z0-9_{}/-]+", arch_text)
        }
        for route in sorted((spec.get("paths") or {}).keys()):
            if _normalize_route_shape(route) not in arch_shapes:
                issues.append(f"route missing in ARCHITECTURE.md: {route}")

    # (b) Every AWS service used in template.yaml must appear in system-context mermaid block
    mermaid_blocks = re.findall(r"```mermaid\n(.*?)```", arch_text, flags=re.S)
    sys_ctx = mermaid_blocks[0].lower() if mermaid_blocks else ""
    if template_path.is_file():
        tpl = template_path.read_text(encoding="utf-8")
        service_checks = [
            ("Lambda", r"AWS::Serverless::Function|AWS::Lambda::Function", "lambda"),
            ("ApiGateway", r"AWS::Serverless::HttpApi|AWS::ApiGateway", "api gateway"),
            ("DynamoDB", r"AWS::DynamoDB::Table", "dynamodb"),
            ("S3", r"AWS::S3::Bucket", "s3"),
            ("Scheduler", r"AWS::Scheduler::Schedule", "scheduler"),
            ("SQS", r"AWS::SQS::Queue", "sqs"),
            ("Polly", r"polly:SynthesizeSpeech", "polly"),
            ("Transcribe", r"transcribe:StartTranscriptionJob", "transcribe"),
            ("Bedrock", r"bedrock:InvokeModel|bedrock:Converse", "bedrock"),
        ]
        for label, tpl_pat, ctx_token in service_checks:
            if re.search(tpl_pat, tpl) and ctx_token not in sys_ctx:
                issues.append(f"service {label} in template.yaml missing from system context")

    # (c) Generated SVGs and index.json hash must match ARCHITECTURE.md
    if not index_path.is_file():
        issues.append("web/public/architecture/index.json missing")
    else:
        idx = json.loads(index_path.read_text(encoding="utf-8"))
        expected_hash = hashlib.sha256(arch_path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        if idx.get("architecture_sha256") != expected_hash:
            issues.append(
                "architecture SVGs out of date (hash mismatch with ARCHITECTURE.md; "
                "run scripts/generate_arch_assets.py)"
            )
        diagrams = idx.get("diagrams") or []
        if not diagrams:
            issues.append("index.json has no diagrams")
        for d in diagrams:
            svg_file = index_path.parent / str(d.get("file", ""))
            if not svg_file.is_file():
                issues.append(f"missing SVG file: {svg_file.name}")

    if issues:
        return CheckResult("A-4/E36 architecture drift", "FAIL", "; ".join(issues))
    return CheckResult(
        "A-4/E36 architecture drift",
        "PASS",
        "Routes, AWS services, SVGs, and ARCHITECTURE.md hash match",
    )


def check_bg_photo_credits() -> CheckResult:
    """FR-1: every photo under web/public/bg/ must have a row in CREDITS.md."""
    bg_dir = ROOT / "web" / "public" / "bg"
    if not bg_dir.is_dir():
        return CheckResult("FR-1 photo credits", "SKIP", "web/public/bg/ not present")
    images = sorted(p for p in bg_dir.iterdir() if p.suffix.lower() in {".webp", ".jpg", ".png"})
    if not images:
        return CheckResult("FR-1 photo credits", "SKIP", "No images in web/public/bg/")
    credits_path = bg_dir / "CREDITS.md"
    if not credits_path.is_file():
        return CheckResult("FR-1 photo credits", "FAIL", "web/public/bg/CREDITS.md missing")
    credited: set[str] = set()
    for line in credits_path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s.startswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if len(cells) >= 6 and cells[0].lower() != "file" and not set(cells[0]) <= {"-", " "}:
                credited.add(cells[0].removesuffix(".jpg").removesuffix(".webp"))
    missing: list[str] = []
    oversize: list[str] = []
    for img in images:
        stem = re.sub(r"-(640|1280)$", "", img.stem)
        if stem not in credited:
            missing.append(img.name)
        if img.stat().st_size > 200 * 1024:
            oversize.append(f"{img.name} ({img.stat().st_size // 1024} KB)")
    issues: list[str] = []
    if missing:
        issues.append(f"uncredited: {', '.join(missing)}")
    if oversize:
        issues.append(f"over 200 KB: {', '.join(oversize)}")
    if issues:
        return CheckResult("FR-1/FR-2 photo credits", "FAIL", "; ".join(issues))
    return CheckResult(
        "FR-1/FR-2 photo credits",
        "PASS",
        f"All {len(images)} background image(s) credited and <= 200 KB",
    )


def main() -> int:
    checks = [
        check_root_documents(),
        check_code_layout(),
        check_domain_imports(),
        check_template_iam_wildcards(),
        check_prompt_roles(),
        check_readme_banned_claims(),
        check_commit_timestamps(),
        check_architecture_drift(),
        check_bg_photo_credits(),
    ]
    failed = False
    for res in checks:
        print(f"[{res.status:4s}] {res.name}: {res.detail}")
        if res.status == "FAIL":
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
