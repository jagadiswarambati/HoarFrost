"""Generate and assert golden parity vectors shared with web/src/lib/risk.ts (F2)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hoarfrost.domain.config import load_thresholds
from hoarfrost.domain.risk import classify_level, estimate_ground_temp_c

GOLDEN_PATH = Path(__file__).resolve().parents[3] / "contracts" / "golden_risk_vectors.json"


def _build_vectors() -> dict[str, Any]:
    cfg = load_thresholds()
    cases: list[tuple[float, float, float, float, float]] = [
        # (temp_2m_c, cloud_cover_pct, wind_ms, site_adjust_c, threshold_c)
        (2.4, 0.0, 0.3, 1.0, 1.0),
        (3.0, 0.0, 0.0, 0.0, 1.0),
        (3.0, 0.0, 0.0, 1.0, 1.0),
        (3.0, 0.0, 0.0, 2.0, 1.0),
        (3.0, 100.0, 0.0, 0.0, 1.0),
        (3.0, 0.0, 4.0, 0.0, 1.0),
        (3.0, 0.0, 8.0, 0.0, 1.0),
        (5.5, 10.0, 1.0, 1.0, 1.0),
        (4.0, 0.0, 0.0, 0.0, 1.0),
        (5.5, 0.0, 0.0, 0.0, 1.0),
        (5.6, 0.0, 0.0, 0.0, 1.0),
        (2.5, 50.0, 2.0, 0.0, 0.0),
        (2.5, 50.0, 2.0, 1.0, 0.0),
        (0.0, 0.0, 0.0, 0.0, -2.0),
        (-1.5, 25.0, 1.2, 0.0, -2.0),
        (-3.0, 0.0, 0.5, 1.0, -2.0),
        (1.0, 80.0, 3.0, 0.0, 1.0),
        (1.0, 100.0, 4.0, 0.0, 1.0),
        (10.0, 0.0, 0.0, 0.0, 1.0),
        (12.0, 100.0, 6.0, 0.0, 0.0),
        (6.0, 20.0, 0.8, 1.0, 1.0),
        (4.5, 15.0, 2.5, 0.0, 1.0),
        (3.2, 5.0, 0.4, 1.0, 0.0),
        (7.2, 0.0, 0.0, 0.0, 1.0),
        (0.5, 90.0, 1.5, 0.0, 0.0),
        (2.0, 30.0, 3.9, 0.0, 1.0),
        (2.0, 30.0, 4.1, 0.0, 1.0),
        (3.8, 60.0, 0.2, 1.0, 1.0),
        (4.2, 0.0, 1.5, 0.5, 1.0),
        (1.8, 45.0, 2.2, 1.5, 0.0),
        (6.5, 75.0, 0.0, 1.0, 1.0),
        (0.0, 100.0, 0.0, 0.0, 0.0),
        (3.0, 50.0, 0.0, 0.0, 0.0),
        (4.1, 10.0, 0.7, 1.0, 1.0),
        (2.9, 0.0, 0.4, 1.0, 1.0),
        (-0.5, 0.0, 0.0, 1.0, -2.0),
    ]
    vectors = []
    for t2m, cloud, wind, site_adj, threshold in cases:
        t_ground = estimate_ground_temp_c(
            t2m,
            cloud,
            wind,
            coeff_a_c=cfg.rad_coeff_a_c,
            wind_scale_b_ms=cfg.wind_scale_b_ms,
            site_adjust_c=site_adj,
        )
        level = classify_level(t_ground, threshold, watch_margin_c=cfg.watch_margin_c)
        vectors.append(
            {
                "temp_2m_c": t2m,
                "cloud_cover_pct": cloud,
                "wind_ms": wind,
                "site_adjust_c": site_adj,
                "threshold_c": threshold,
                "expected_t_ground_c": round(t_ground, 6),
                "expected_level": str(level),
            }
        )
    return {
        "params": {
            "rad_coeff_a_c": cfg.rad_coeff_a_c,
            "wind_scale_b_ms": cfg.wind_scale_b_ms,
            "watch_margin_c": cfg.watch_margin_c,
        },
        "vectors": vectors,
    }


def test_golden_risk_vectors_match_domain_engine() -> None:
    payload = _build_vectors()
    if not GOLDEN_PATH.is_file():
        GOLDEN_PATH.parent.mkdir(parents=True, exist_ok=True)
        GOLDEN_PATH.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    existing = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
    assert len(existing["vectors"]) >= 30
    assert existing == payload
