"""Optimise background photography into 1280w and 640w WebP assets (F1, FR-1, FR-2).

Dev-only script using Pillow. Fails if:
- Any source file lacks a matching row in web/public/bg/CREDITS.md (FR-1), or
- Any generated output exceeds 200 KB (FR-2).
Also emits web/src/lib/bgManifest.json with the slide list and build-time footer credit (FR-4).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SRC = ROOT / "web" / "assets-src" / "bg"
DEFAULT_OUT = ROOT / "web" / "public" / "bg"
DEFAULT_CREDITS = DEFAULT_OUT / "CREDITS.md"
DEFAULT_MANIFEST = ROOT / "web" / "src" / "lib" / "bgManifest.json"

MAX_BYTES = 200 * 1024  # 200 KB (FR-2)
TARGET_RATIO = 16 / 9
WIDTHS = (1280, 640)


def parse_credits(credits_path: Path) -> dict[str, dict[str, str]]:
    """Parse markdown table rows from CREDITS.md keyed by file stem."""
    if not credits_path.is_file():
        raise FileNotFoundError(f"Missing credits file: {credits_path}")
    rows: dict[str, dict[str, str]] = {}
    for line in credits_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        if len(cells) < 6 or cells[0].lower() == "file" or set(cells[0]) <= {"-", " "}:
            continue
        stem = cells[0].removesuffix(".jpg").removesuffix(".jpeg").removesuffix(".png")
        rows[stem] = {
            "file": stem,
            "title": cells[1],
            "creator": cells[2],
            "source_url": cells[3],
            "licence": cells[4],
            "date_checked": cells[5],
        }
    return rows


def _crop_to_aspect(img: Image.Image, target_ratio: float) -> Image.Image:
    width, height = img.size
    current_ratio = width / height
    if abs(current_ratio - target_ratio) < 0.01:
        return img
    if current_ratio > target_ratio:
        new_width = round(height * target_ratio)
        left = (width - new_width) // 2
        return img.crop((left, 0, left + new_width, height))
    new_height = round(width / target_ratio)
    top = (height - new_height) // 2
    return img.crop((0, top, width, top + new_height))


def _save_webp_under_limit(
    img: Image.Image,
    dest: Path,
    *,
    width: int,
    quality: int,
    max_bytes: int,
) -> int:
    height = round(width / TARGET_RATIO)
    resized = img.resize((width, height), Image.Resampling.LANCZOS)
    current_q = quality
    while current_q >= 40:
        resized.save(dest, format="WEBP", quality=current_q, method=6)
        size = dest.stat().st_size
        if size <= max_bytes:
            return size
        current_q -= 6
    raise RuntimeError(
        f"Generated {dest.name} is {dest.stat().st_size} bytes (> {max_bytes} bytes limit)"
    )


def optimize_directory(
    src_dir: Path,
    out_dir: Path,
    credits_path: Path,
    *,
    manifest_path: Path | None = None,
    quality: int = 72,
    max_bytes: int = MAX_BYTES,
) -> list[dict[str, object]]:
    """Convert all JPG/PNG files in src_dir to 1280w and 640w WebP with metadata stripped."""
    credits = parse_credits(credits_path)
    sources = sorted(
        p
        for p in src_dir.iterdir()
        if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg", ".png"}
    )
    if not sources:
        raise RuntimeError(f"No source images found in {src_dir}")

    missing = [p.stem for p in sources if p.stem not in credits]
    if missing:
        raise RuntimeError(f"FR-1 violation: missing CREDITS.md row(s) for: {', '.join(missing)}")

    out_dir.mkdir(parents=True, exist_ok=True)
    slides: list[dict[str, object]] = []
    creators: list[str] = []

    for src in sources:
        meta = credits[src.stem]
        if (
            meta["creator"]
            and "user-provided" not in meta["creator"].lower()
            and meta["creator"] not in creators
        ):
            creators.append(meta["creator"])

        with Image.open(src) as raw:
            oriented = ImageOps.exif_transpose(raw)
            rgb = oriented.convert("RGB")
            cropped = _crop_to_aspect(rgb, TARGET_RATIO)
            sizes: dict[str, int] = {}
            for width in WIDTHS:
                dest = out_dir / f"{src.stem}-{width}.webp"
                sizes[str(width)] = _save_webp_under_limit(
                    cropped, dest, width=width, quality=quality, max_bytes=max_bytes
                )
        slides.append(
            {
                "id": src.stem,
                "src1280": f"/bg/{src.stem}-1280.webp",
                "src640": f"/bg/{src.stem}-640.webp",
                "width": 1280,
                "height": 720,
                "bytes1280": sizes["1280"],
                "bytes640": sizes["640"],
            }
        )

    creator_text = ", ".join(creators) if creators else "listed creators"
    footer_credit = (
        f"Photos: {creator_text}, via Unsplash. "
        "Illustrative; the people pictured do not use or endorse Hoarfrost."
    )
    if manifest_path is not None:
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"footerCredit": footer_credit, "slides": slides}
        manifest_path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    return slides


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Optimise F1 background photography.")
    parser.add_argument("--src", default=str(DEFAULT_SRC))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--credits", default=str(DEFAULT_CREDITS))
    parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    parser.add_argument("--quality", type=int, default=72)
    args = parser.parse_args(argv)

    try:
        slides = optimize_directory(
            Path(args.src),
            Path(args.out),
            Path(args.credits),
            manifest_path=Path(args.manifest) if args.manifest else None,
            quality=args.quality,
        )
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    total_1280 = sum(int(s["bytes1280"]) for s in slides)  # type: ignore[arg-type]
    total_640 = sum(int(s["bytes640"]) for s in slides)  # type: ignore[arg-type]
    for s in slides:
        print(
            f"[OK] {s['id']}: 1280w={int(s['bytes1280']) / 1024:.1f} KB, "  # type: ignore[arg-type]
            f"640w={int(s['bytes640']) / 1024:.1f} KB"  # type: ignore[arg-type]
        )
    print(f"Total 1280w: {total_1280 / 1024:.1f} KB | Total 640w: {total_640 / 1024:.1f} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
