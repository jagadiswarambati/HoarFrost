# ADR-0002: Layered hexagonal architecture and runtime boundaries

- **Status:** Accepted
- **Date:** 2026-12-20
- **Deciders:** Lead engineer (Layer 0)

## Context

Hoarfrost must stay testable offline, honest, secure, and deployable as a small serverless stack within a tight hackathon deadline. `RULES.md` section 3 defines the binding architectural constraints (A-1 through A-8).

## Decision

We adopt the following boundaries from day one (L0):

1. **Hexagonal layering (A-1, A-8):** Backend code lives under `backend/src/hoarfrost/` with `domain/`, `ports/`, `adapters/`, `i18n/`, `handlers/`, `prompts/`, and `config/` (plus JSON config in `backend/config/`). `domain/` is pure: no `boto3`, `botocore`, HTTP clients, `adapters`, `handlers`, or direct clock/randomness calls except through ports. Enforced automatically by `scripts/verify_rules.py` (and `tests/unit/test_architecture.py` as domain grows).
2. **Thin handlers (A-2):** Handlers in `handlers/` parse, validate, call domain/ports, and format responses using the error model from `RULES.md` section 8.
3. **One codebase, up to two Lambdas (A-3):** `ApiFunction` and (optional W5) `ScheduledFunction` share one package and each receives its own least-privilege IAM role.
4. **Diagram/spec alignment (A-4):** `ARCHITECTURE.md` and `docs/openapi.json` stay in sync with deployed code; structural changes update `ARCHITECTURE.md` in the same commit.
5. **Single DynamoDB table (A-5):** One table `hoarfrost`, on-demand, TTL attribute `ttl`; expired items are also filtered on read (`R-5`).
6. **Static frontend export (A-6):** `web/` is a Next.js static export (`output: 'export'`) talking only to the HTTP API; no SSR.
7. **Region parameterisation (A-7):** AWS region is never hard-coded; the chosen region will be recorded in `docs/adr/0001-region.md` during Human Gate H1 before Layer 1.

## Consequences

- Domain logic can be unit-tested and property-tested quickly with zero AWS or network calls.
- OpenAPI schemas and TypeScript API types stay generated from code (`make openapi`) and checked for drift in CI.
- Adding a new AWS service or route requires updating `template.yaml`, `ARCHITECTURE.md`, and `docs/openapi.json` together.
