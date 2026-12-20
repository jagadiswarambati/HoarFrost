# ADR-0004: Lambda architecture (`x86_64`) trade-off under `RULES.md` U-1

- **Status:** Accepted
- **Date:** 2026-12-20
- **Deciders:** Product owner, lead engineer (Layer 1)

## Context

`RULES.md` U-1 states:

> Prefer `arm64` (Graviton) Lambda built with `sam build --use-container`. If Docker is unavailable use `x86_64` and record the trade-off.

On the local Intel-based Windows development machine:
- Docker Desktop CLI (`29.6.2`) is installed, **but the Docker daemon is not running** (`open //./pipe/dockerDesktopLinuxEngine: The system cannot find the file specified`), so `sam build --use-container` cannot run currently.
- The product owner prefers `x86_64` for local build speed and native parity on the Intel host.

## Decision

Configure `Architectures: [x86_64]` for `ApiFunction` in `template.yaml` (and any future Lambda sharing the package until Docker is enabled).

## Consequences

- **Pros:** Complies with `RULES.md` U-1's explicit fallback clause; fast local SAM builds without container/QEMU overhead when Docker daemon is unavailable.
- **Trade-offs:** Slightly higher per-GB-second Lambda cost and energy footprint than `arm64` (Graviton2).
- **Revisit trigger:** If Docker Desktop is started and Linux wheel compatibility is verified via `sam build --use-container`, we can switch `Architectures` to `[arm64]` in a follow-up change.
- **Risk to watch:** On Windows, Python packages with native C extensions (such as `pydantic-core`) built *without* `--use-container` can fail on Lambda Linux unless manylinux wheels are fetched explicitly. `backend/build_lambda.py` (invoked via `backend/Makefile` and SAM `BuildMethod: makefile`) installs `--platform manylinux2014_x86_64 --implementation cp --python-version 3.12 --only-binary=:all:` and fails the build if `_pydantic_core.cpython-312-*.so` is missing or any `.pyd` appears.
