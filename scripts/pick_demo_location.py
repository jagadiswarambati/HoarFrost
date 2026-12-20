"""Human-run helper to compare tonight's forecast across cold-belt Indian candidates (H3).

Not run in CI or unit tests.
"""

from __future__ import annotations

import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND_SRC = ROOT / "backend" / "src"

CANDIDATES = (
    ("Churu, RJ", 28.30, 74.96),
    ("Hisar, HR", 29.15, 75.72),
    ("Amritsar, PB", 31.63, 74.87),
    ("Meerut, UP", 28.98, 77.71),
    ("Dehradun, UK", 30.32, 78.03),
    ("Kufri/Shimla, HP", 31.10, 77.26),
    ("Srinagar, JK", 34.08, 74.80),
)


class _UtcClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


def main() -> int:
    sys.path.insert(0, str(BACKEND_SRC))
    from hoarfrost.adapters.open_meteo import OpenMeteoProvider
    from hoarfrost.domain.config import load_thresholds
    from hoarfrost.domain.models import CropClass
    from hoarfrost.domain.risk import assess_night
    from hoarfrost.domain.timeutil import night_anchor_date

    clock = _UtcClock()
    anchor = night_anchor_date(clock.now())
    provider = OpenMeteoProvider(clock=clock)
    config = load_thresholds()

    print(f"Anchor night: {anchor.isoformat()} (22:00-07:00 IST)")
    print(f"{'LOCATION':<18} {'LAT':>6} {'LON':>6} {'MIN_T2M':>8} {'T_GND':>7} {'LEVEL'}")
    print("-" * 62)
    for name, lat, lon in CANDIDATES:
        try:
            weather = provider.get_window(lat, lon, anchor)
            assessment = assess_night(
                weather.points,
                anchor_date=anchor,
                crops=[CropClass.SENSITIVE],
                config=config,
            )
            temps = [p.temp_2m_c for p in assessment.inputs if p.temp_2m_c is not None]
            min_t2m = f"{min(temps):.1f}" if temps else "n/a"
            t_gnd = f"{assessment.t_ground_c:.1f}" if assessment.t_ground_c is not None else "n/a"
            print(f"{name:<18} {lat:>6.2f} {lon:>6.2f} {min_t2m:>8} {t_gnd:>7} {assessment.level}")
        except Exception as exc:
            print(f"{name:<18} {lat:>6.2f} {lon:>6.2f} {'ERR':>8} {'ERR':>7} {exc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
