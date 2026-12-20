# HANDOFF.md — Hoarfrost layer handoff log

> Each completed layer appends one entry below describing what now exists, exposed interfaces, decisions made, and open issues. A fresh agent or developer session reads this file right after `RULES.md` and `ARCHITECTURE.md` to resume cleanly without losing context.

---

## Entries

### L0 — Foundation and contracts (2026-12-20)

- **Role:** AWS Solutions Architect (contract-first design; Operational Excellence & Reliability).
- **What now exists:**
  - Four root documents: `README.md`, `PROMPT.md`, `RULES.md`, `ARCHITECTURE.md` (status banner notes L0 foundation; diagrams unchanged).
  - Root scaffolding: `LICENSE` (MIT), `.gitignore`, `.editorconfig`, `.env.example` (names only), `Makefile`, `.github/workflows/ci.yml`.
  - Backend package layout under `backend/src/hoarfrost/`: `domain/`, `ports/`, `adapters/`, `i18n/`, `handlers/`, `prompts/`, `config/`, plus `backend/config/`.
  - `backend/pyproject.toml`: pinned deps (`aws-lambda-powertools==3.42.1`, `pydantic==2.14.4`; dev: `ruff==0.17.8`, `mypy==2.5.0`, `pytest==9.2.0`, `pytest-cov==7.1.0`, `hypothesis==6.177.1`, `moto==5.2.7`, `pip-audit==2.10.1`, `jsonschema==4.26.0`), ruff line length 100 (`T20` no-print on backend), mypy strict on `domain` & `ports`, pytest coverage gate `--cov-fail-under=80`.
  - `backend/src/hoarfrost/handlers/api.py`: `APIGatewayHttpResolver(enable_validation=True)` with only `GET /health` returning `{"status":"ok","version":"0.1.0"}` plus RULES.md §8 error-model handlers for 404/500.
  - `scripts/export_openapi.py` -> generates deterministic `docs/openapi.json` (OpenAPI 3.1.0) from Powertools resolver.
  - `web/`: Next.js `16.5.3` static export (`output: "export"`), React `19.3.1`, TypeScript `5.9.3` (`strict: true`, `typeRoots: ["./node_modules/@types"]`), ESLint `9.39.5` (`eslint-config-next/core-web-vitals` + full `jsx-a11y` recommended + `react/no-danger`), Prettier `3.10.3`, Vitest `5.1.2`, `openapi-typescript` `7.13.0` (`web/src/api/schema.d.ts`), honest placeholder page + test.
  - `scripts/verify_rules.py`: automated checks for D-1 (root docs), A-8 (layout), A-1 (`domain/` import purity), S-1 (IAM wildcard scan, skips until `template.yaml` in L1), L-7 (`ROLE:` in every PROMPT.md layer), H-1 (banned README claims), P-5 (commit timestamps inside 17 Dec 08:00 to 20 Dec 23:59 IST).
  - `scripts/smoke.py`: smoke ladder with `--api`, `--only`, `--skip-live`, stub step `S0` ("ladder runs").
  - Docs: `docs/requirements.md`, `docs/edge-cases.md`, `docs/contracts.md` (single source of truth), `docs/adr/0000-template.md`, `docs/adr/0002-architecture.md`, `docs/adr/0003-local-python-version.md`.
- **Tool versions recorded:** Python `3.13.7` (local; ADR-0003 targets Python 3.12 in CI/Lambda), Node `v24.19.0`, npm `12.0.2`, GNU Make `4.4.1` (installed via winget `ezwinports.make`), AWS CLI `2.40.3`, SAM CLI `1.172.1`, Docker `29.6.2`, git `2.54.0.windows.1`, uv `0.11.28`.
- **Region placeholder:** Not yet selected. Pending Human Gate **H1** (`docs/adr/0001-region.md`) before Layer 1.
- **How contracts are generated:** `make openapi` runs `scripts/export_openapi.py` (writes `docs/openapi.json` from Powertools resolver) then `npm --prefix web run gen:api` (writes `web/src/api/schema.d.ts` via `openapi-typescript`). `make check` enforces `git diff --exit-code docs/openapi.json web/src/api/schema.d.ts`.
- **Open items before L1:**
  - Product owner confirmation of H0 (AWS IAM admin credentials, billing alert, Builder Center student verification, event Rules page read).
  - Human Gate H1: verify Polly Kajal (hi-IN neural), Transcribe hi-IN, and Bedrock model availability in chosen region; commit `docs/adr/0001-region.md`.
  - Restart terminal or ensure `ezwinports.make` bin directory is on `PATH` to invoke bare `make`.

