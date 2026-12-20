# ADR-0006: Initial JS bundle size (`176.4 KB` gzip) under Next.js 16 + React 19

- **Status:** Accepted
- **Date:** 2026-12-20
- **Deciders:** Lead engineer (Layer 7)

## Context

`RULES.md` Q-10 targets at most `150 KB` gzip of initial JS. Our Layer 7 static build (`next@16.5.3`, `react@19.3.1`, zero extra runtime UI libraries, plain CSS) measured:

- `web/out/index.html`: **176.4 KB gzip** across 8 JS chunks
- `web/out/tonight/index.html`: **178.7 KB gzip** across 8 JS chunks
- Total across all routes in `out/_next/static/chunks/`: **184.6 KB gzip**

Almost the entire payload is the Next.js 16 + React 19 framework runtime itself (our application code is ~6 KB gzip total).

## Decision

Keep Next.js 16 + React 19 static export (`output: 'export'`, `trailingSlash: true`) with zero third-party UI/icon/chart libraries, and accept the **26.4 KB** framework baseline overrun above 150 KB rather than introducing a framework downgrade mid-hackathon.

## Consequences

- Honest deviation recorded against `RULES.md` Q-10 (we report `176.4 KB` gzip, never "under 150 KB").
- Font files (`Noto Sans Devanagari` via `next/font/google`) are self-hosted `.woff2` subsets with `display: "swap"`.
- Any future route (`/architecture`) stays code-split cleanly so `/` stays minimal.
