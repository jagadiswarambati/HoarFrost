#!/usr/bin/env bash
# Extract each ```mermaid block from ARCHITECTURE.md and render SVGs into web/public/architecture/.
# Requires @mermaid-js/mermaid-cli (dev tool only; never a runtime dependency).
# Falls back to committed static SVGs recorded in docs/adr/0007-architecture-diagram-rendering.md.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ARCH_MD="$ROOT_DIR/ARCHITECTURE.md"
OUT_DIR="$ROOT_DIR/web/public/architecture"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

mkdir -p "$OUT_DIR"

if ! command -v mmdc >/dev/null 2>&1; then
  echo "mmdc (@mermaid-js/mermaid-cli) not installed; keeping committed SVGs (see docs/adr/0007)." >&2
  exit 1
fi

PUPPETEER_CFG="$TMP_DIR/puppeteer.json"
cat > "$PUPPETEER_CFG" <<'EOF'
{
  "args": ["--no-sandbox", "--disable-setuid-sandbox"]
}
EOF

NAMES=(
  "01-system-context"
  "02-layered-code"
  "03-judge-path"
  "04-data-model"
  "05-risk-and-modules"
  "06-security-degradation"
)

python3 - "$ARCH_MD" "$TMP_DIR" <<'PY'
import re, sys
from pathlib import Path
text = Path(sys.argv[1]).read_text(encoding="utf-8")
blocks = re.findall(r"```mermaid\n(.*?)```", text, flags=re.S)
out = Path(sys.argv[2])
for idx, block in enumerate(blocks, start=1):
    (out / f"{idx:02d}.mmd").write_text(block, encoding="utf-8")
print(f"Extracted {len(blocks)} mermaid blocks")
PY

for i in "${!NAMES[@]}"; do
  num=$(printf "%02d" $((i + 1)))
  mmd="$TMP_DIR/${num}.mmd"
  svg="$OUT_DIR/${NAMES[$i]}.svg"
  if [[ -f "$mmd" ]]; then
    mmdc -i "$mmd" -o "$svg" -p "$PUPPETEER_CFG" -b "#ffffff"
    echo "Rendered $svg"
  fi
done
