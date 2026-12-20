"""Export docs/openapi.json from the Powertools APIGatewayHttpResolver."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND_SRC = ROOT / "backend" / "src"
DEFAULT_OUT_PATH = ROOT / "docs" / "openapi.json"


def main(argv: list[str] | None = None) -> int:
    """Generate and write the deterministic OpenAPI JSON specification."""
    parser = argparse.ArgumentParser(description="Export OpenAPI JSON from Powertools resolver.")
    parser.add_argument(
        "--out",
        default=str(DEFAULT_OUT_PATH),
        help="Destination path for generated OpenAPI JSON (default: docs/openapi.json)",
    )
    args = parser.parse_args(argv)
    out_path = Path(args.out)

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
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(parsed, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
