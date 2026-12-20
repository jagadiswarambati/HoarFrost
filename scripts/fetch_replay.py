"""Human-run helper to download a historical night from Open-Meteo archive (H3).

Not run in CI or unit tests.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.parse
import urllib.request
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND_SRC = ROOT / "backend" / "src"
DEFAULT_OUT_DIR = ROOT / "backend" / "tests" / "fixtures"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
HOURLY_FIELDS = (
    "temperature_2m",
    "dew_point_2m",
    "cloud_cover",
    "wind_speed_10m",
    "soil_temperature_0cm",
)


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", text.strip().lower()).strip("_")
    return slug[:48] or "night"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fetch a cold-night replay fixture (H3).")
    parser.add_argument("--lat", type=float, required=True, help="Latitude (6..38)")
    parser.add_argument("--lon", type=float, required=True, help="Longitude (68..98)")
    parser.add_argument("--date", required=True, help="Night anchor date YYYY-MM-DD")
    parser.add_argument("--label", required=True, help="Human-readable label for the replay")
    parser.add_argument("--location", default="", help="Optional location name")
    parser.add_argument("--id", default="", help="Optional scenario id slug")
    parser.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR), help="Output fixtures directory")
    args = parser.parse_args(argv)

    anchor = date.fromisoformat(args.date)
    start_date = anchor.isoformat()
    end_date = (anchor + timedelta(days=1)).isoformat()
    lat = round(args.lat, 2)
    lon = round(args.lon, 2)

    params = urllib.parse.urlencode(
        {
            "latitude": lat,
            "longitude": lon,
            "start_date": start_date,
            "end_date": end_date,
            "hourly": ",".join(HOURLY_FIELDS),
            "wind_speed_unit": "ms",
            "timezone": "Asia/Kolkata",
        }
    )
    url = f"{ARCHIVE_URL}?{params}"
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=15.0) as resp:
        raw = json.loads(resp.read().decode("utf-8"))

    sys.path.insert(0, str(BACKEND_SRC))
    from hoarfrost.adapters.open_meteo import parse_open_meteo_hourly

    parse_open_meteo_hourly(raw)  # Validate before writing

    scenario_id = args.id.strip() or _slugify(f"{args.label}_{start_date}")
    fixture = {
        "metadata": {
            "id": scenario_id,
            "label": args.label,
            "location": args.location or f"{lat},{lon}",
            "lat": lat,
            "lon": lon,
            "night_date": start_date,
            "source_url": url,
            "fetched_at": datetime.now(UTC).isoformat(),
        },
        "hourly_units": raw["hourly_units"],
        "hourly": raw["hourly"],
    }
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"replay_{scenario_id}.json"
    out_path.write_text(json.dumps(fixture, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote validated replay fixture: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
