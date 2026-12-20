"""Verify WCAG 2.2 AA contrast ratios for PROMPT_FRONTEND.md section 2.2 tokens."""

from __future__ import annotations

TOKENS: dict[str, str] = {
    "--night-900": "#0B1220",
    "--night-800": "#111B2E",
    "--night-700": "#1B2A44",
    "--text": "#EAF2FA",
    "--muted": "#B6C4D8",
    "--frost": "#7CCBF2",
    "--low": "#5EE28A",
    "--watch": "#FBBF24",
    "--high": "#FF8A8A",
    "--on-frost": "#04121F",
}

# (foreground_token_or_hex, background_token_or_hex, min_ratio, category)
PAIRS: list[tuple[str, str, float, str]] = [
    ("--text", "--night-900", 4.5, "text"),
    ("--text", "--night-800", 4.5, "text"),
    ("--muted", "--night-900", 4.5, "text"),
    ("--muted", "--night-800", 4.5, "text"),
    ("--frost", "--night-900", 4.5, "text"),
    ("--frost", "--night-800", 4.5, "text"),
    ("--low", "--night-900", 4.5, "text"),
    ("--low", "--night-800", 4.5, "text"),
    ("--watch", "--night-900", 4.5, "text"),
    ("--watch", "--night-800", 4.5, "text"),
    ("--high", "--night-900", 4.5, "text"),
    ("--high", "--night-800", 4.5, "text"),
    ("--on-frost", "--frost", 4.5, "text"),
    # Focus ring & semantic indicator UI pairs (WCAG non-text contrast >= 3:1)
    ("--frost", "--night-900", 3.0, "ui"),
    ("--frost", "--night-800", 3.0, "ui"),
    ("--low", "--night-800", 3.0, "ui"),
    ("--watch", "--night-800", 3.0, "ui"),
    ("--high", "--night-800", 3.0, "ui"),
    # Worst-case white text over 75% black scrim on pure white photo pixel (#404040)
    ("#FFFFFF", "#404040", 4.5, "text"),
]


def _resolve(color: str) -> str:
    return TOKENS.get(color, color)


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    cleaned = hex_color.lstrip("#")
    if len(cleaned) != 6:
        raise ValueError(f"Expected 6-digit hex color, got {hex_color!r}")
    return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))


def _relative_luminance(hex_color: str) -> float:
    r, g, b = _hex_to_rgb(hex_color)

    def _channel(c: int) -> float:
        s = c / 255.0
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4

    return 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)


def contrast_ratio(fg: str, bg: str) -> float:
    l1 = _relative_luminance(_resolve(fg))
    l2 = _relative_luminance(_resolve(bg))
    lighter, darker = (l1, l2) if l1 >= l2 else (l2, l1)
    return (lighter + 0.05) / (darker + 0.05)


def main() -> int:
    failed = False
    for fg, bg, minimum, category in PAIRS:
        ratio = contrast_ratio(fg, bg)
        ok = ratio >= minimum
        status = "PASS" if ok else "FAIL"
        print(
            f"[{status}] ({category:4s}) {fg:10s} on {bg:11s}: {ratio:5.2f}:1 (min {minimum:.1f}:1)"
        )
        if not ok:
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
