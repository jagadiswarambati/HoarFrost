# ADR-0003: Local Python 3.13.7 with Python 3.12 runtime target

- **Status:** Accepted
- **Date:** 2026-12-20
- **Deciders:** Product owner, lead engineer

## Context

`RULES.md` Q-1 specifies Python 3.12 to match the AWS Lambda `python3.12` runtime. On the local Windows development machine, only Python `3.13.7` is installed, and the product owner explicitly requested continuing with the existing Python installation without upgrading or installing another interpreter.

## Decision

- Keep `requires-python = ">=3.12"` in `backend/pyproject.toml`.
- Configure `ruff` (`target-version = "py312"`) and `mypy` (`python_version = "3.12"`) to target Python 3.12 syntax and typing semantics.
- Run GitHub Actions CI and AWS Lambda builds (`template.yaml` / `sam build --use-container` in L1+) on Python 3.12.
- Run local development commands against the existing Python `3.13.7` interpreter in `backend/.venv`.

## Consequences

- No Python 3.13-only syntax or stdlib APIs can pass `ruff` or `mypy` checks.
- Local tests run immediately without changing system Python installations.
- Risk of minor dependency wheel differences between 3.13 locally and 3.12 in Lambda is mitigated by CI running on Python 3.12 and SAM building Lambda artifacts for 3.12.
