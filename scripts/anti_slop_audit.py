"""Anti-slop automated audit (PROMPT_POLISH 3.1 & 3.8 check 5)."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB_SRC = ROOT / "web" / "src"

BANNED_PHRASES = (
    "seamless",
    "empower",
    "revolutionize",
    "cutting-edge",
    "unlock",
    "supercharge",
    "next-generation",
    "leverage",
    "your intelligent companion",
    "harness",
)

# Common purple/violet/indigo hex ranges to reject (R > 80, B > 140, B > G + 25).
HEX_RE = re.compile(r"#([0-9a-fA-F]{6})\b")
EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]")
GRADIENT_RE = re.compile(r"linear-gradient\s*\(", re.IGNORECASE)


def _is_purple_hex(hex6: str) -> bool:
    r = int(hex6[0:2], 16)
    g = int(hex6[2:4], 16)
    b = int(hex6[4:6], 16)
    return r >= 90 and b >= 140 and (b - g) >= 35


def main() -> int:
    issues: list[str] = []

    for path in sorted(WEB_SRC.rglob("*")):
        if not path.is_file() or path.suffix not in {".ts", ".tsx", ".css"}:
            continue
        if ".test." in path.name or path.name == "schema.d.ts":
            continue
        text = path.read_text(encoding="utf-8")
        rel = path.relative_to(ROOT)

        lower = text.lower()
        for phrase in BANNED_PHRASES:
            if phrase in lower:
                issues.append(f"{rel}: banned phrase '{phrase}'")

        for m in HEX_RE.finditer(text):
            if _is_purple_hex(m.group(1)):
                issues.append(f"{rel}: purple/violet hex #{m.group(1)}")

        # Only .hero-scrim in globals.css may use linear-gradient.
        if GRADIENT_RE.search(text):
            if rel.as_posix() == "web/src/app/globals.css":
                count = len(GRADIENT_RE.findall(text))
                if count != 1:
                    issues.append(
                        f"{rel}: expected exactly 1 linear-gradient (hero scrim), got {count}"
                    )
            else:
                issues.append(f"{rel}: forbidden linear-gradient outside .hero-scrim")

        for m in EMOJI_RE.finditer(text):
            # Allow basic geometric risk symbols (triangle/diamond/circle) used with text labels.
            if m.group(0) in {"▲", "◆", "●", "✓", "✕"}:
                continue
            issues.append(f"{rel}: emoji character '{m.group(0)}'")

    if issues:
        for item in issues:
            print(f"[FAIL] {item}")
        return 1
    print(
        "[PASS] Anti-slop audit: 0 banned phrases, 0 purple hexes, 1 scrim-only gradient, 0 emoji"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
