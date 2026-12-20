"""Export docs/openapi.json from the Powertools APIGatewayHttpResolver."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND_SRC = ROOT / "backend" / "src"
OUT_PATH = ROOT / "docs" / "openapi.json"


def main() -> int:
    """Generate and write the deterministic OpenAPI JSON specification."""
    sys.path.insert(0, str(BACKEND_SRC))
    from hoarfrost import __version__
    from hoarfrost.handlers.api import app

    raw_schema = app.get_openapi_json_schema(
        title="Hoarfrost API",
        version=__version__,
        openapi_version="3.1.0",
        description=(
            "Cold-night action agent API. Frost risk is computed by a transparent "
            "rule-based heuristic; simulated calls and replay data are labelled."
        ),
    )
    parsed = json.loads(raw_schema)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(parsed, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
