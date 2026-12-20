"""Verify WCAG 2.2 AA contrast ratios for BOTH Dark ('night field') and Light ('paper') themes."""

from __future__ import annotations

DARK_TOKENS: dict[str, str] = {
    "--bg": "#14181B",
    "--surface": "#1C2226",
    "--line": "#2E383E",
    "--text": "#E9E6DF",
    "--muted": "#A9B3B8",
    "--accent": "#E0A94A",
    "--on-accent": "#14181B",
    "--cold": "#7FC4D6",
    "--ok": "#8FBF8F",
    "--watch": "#E0A94A",
    "--high": "#F08A7A",
}

LIGHT_TOKENS: dict[str, str] = {
    "--bg": "#F6F3EC",
    "--surface": "#FFFFFF",
    "--line": "#D9D3C7",
    "--text": "#1B2428",
    "--muted": "#56626A",
    "--accent": "#8A5A00",
    "--on-accent": "#FFFFFF",
    "--cold": "#0B5C75",
    "--ok": "#2F6B3A",
    "--watch": "#8A5A00",
    "--high": "#B3362A",
}

THEMES: dict[str, dict[str, str]] = {
    "dark": DARK_TOKENS,
    "light": LIGHT_TOKENS,
}

# (foreground_token_or_hex, background_token_or_hex, min_ratio, category)
PAIRS: list[tuple[str, str, float, str]] = [
    ("--text", "--bg", 4.5, "text"),
    ("--text", "--surface", 4.5, "text"),
    ("--muted", "--bg", 4.5, "text"),
    ("--muted", "--surface", 4.5, "text"),
    ("--accent", "--bg", 4.5, "text"),
    ("--accent", "--surface", 4.5, "text"),
    ("--on-accent", "--accent", 4.5, "text"),
    ("--cold", "--bg", 4.5, "text"),
    ("--cold", "--surface", 4.5, "text"),
    ("--ok", "--bg", 4.5, "text"),
    ("--ok", "--surface", 4.5, "text"),
    ("--watch", "--bg", 4.5, "text"),
    ("--watch", "--surface", 4.5, "text"),
    ("--high", "--bg", 4.5, "text"),
    ("--high", "--surface", 4.5, "text"),
    # Focus ring & semantic UI indicators (WCAG 1.4.11 non-text >= 3.0:1)
    ("--cold", "--bg", 3.0, "ui"),
    ("--cold", "--surface", 3.0, "ui"),
    ("--ok", "--surface", 3.0, "ui"),
    ("--watch", "--surface", 3.0, "ui"),
    ("--high", "--surface", 3.0, "ui"),
]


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


def contrast_ratio(fg_hex: str, bg_hex: str) -> float:
    l1 = _relative_luminance(fg_hex)
    l2 = _relative_luminance(bg_hex)
    lighter, darker = (l1, l2) if l1 >= l2 else (l2, l1)
    return (lighter + 0.05) / (darker + 0.05)


def main() -> int:
    failed = False
    for theme_name, tokens in THEMES.items():
        for fg, bg, minimum, category in PAIRS:
            fg_hex = tokens.get(fg, fg)
            bg_hex = tokens.get(bg, bg)
            ratio = contrast_ratio(fg_hex, bg_hex)
            ok = ratio >= minimum
            status = "PASS" if ok else "FAIL"
            print(
                f"[{status}] ({theme_name:5s} {category:4s}) {fg:10s} on {bg:10s}: "
                f"{ratio:5.2f}:1 (min {minimum:.1f}:1)"
            )
            if not ok:
                failed = True

    # White text over >=70% black scrim on worst-case white pixel (#4D4D4D)
    scrim_ratio = contrast_ratio("#FFFFFF", "#4D4D4D")
    scrim_ok = scrim_ratio >= 4.5
    print(
        f"[{'PASS' if scrim_ok else 'FAIL'}] (hero  text) #FFFFFF    on #4D4D4D   : "
        f"{scrim_ratio:5.2f}:1 (min 4.5:1)"
    )
    if not scrim_ok:
        failed = True

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
