# ADR 0007 — Architecture Diagram Rendering Fallback

- **Status:** Accepted
- **Date:** 2026-12-20
- **Layer:** A1
- **Well-Architected Pillar:** Operational Excellence

## Context

Layer A1 requires exporting each Mermaid diagram from `ARCHITECTURE.md` into `web/public/architecture/*.svg` plus `index.json` so the `/architecture` route renders diagrams without bundling Mermaid in the browser and Amplify builds need no headless browser.

`@mermaid-js/mermaid-cli` (`mmdc`) is not installed in the local development environment. Installing `mermaid-cli` adds a large dev-only headless browser dependency.

## Decision

1. Commit `scripts/render_diagrams.sh` with `--no-sandbox` Puppeteer configuration so any environment with `mmdc` installed can re-render SVGs directly from `ARCHITECTURE.md`.
2. Commit clean, readable, deterministic hand-authored SVGs for all 6 built diagrams (system context, layered code architecture, judge path, DynamoDB data model, risk engine & module registry, and security & graceful degradation), generated alongside `web/public/architecture/index.json` via `scripts/generate_arch_assets.py`.
3. Store the SHA-256 content hash of `ARCHITECTURE.md` and the current git short commit inside `web/public/architecture/index.json` so `scripts/verify_rules.py` fails automatically whenever `ARCHITECTURE.md` changes without updating the SVGs (`E36`).

## Consequences

- Zero runtime JS overhead for Mermaid; Amplify Hosting builds require no browser.
- Every diagram has a verified text alternative (`steps` in `index.json`) and graceful image-load fallback (`E37`, `E38`).
- Updating `ARCHITECTURE.md` requires regenerating `web/public/architecture/` (either via `scripts/render_diagrams.sh` where `mmdc` exists, or `scripts/generate_arch_assets.py` for the committed SVGs).
