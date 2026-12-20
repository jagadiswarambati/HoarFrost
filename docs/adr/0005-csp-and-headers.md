# ADR-0005: Security headers and Report-Only CSP on Amplify Hosting

- **Status:** Accepted
- **Date:** 2026-12-20
- **Deciders:** Product owner, lead engineer (Layer 7)

## Context

`RULES.md` S-11 requires web security headers (`X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy: microphone=(self)`, and a CSP). Two constraints apply to Hoarfrost's Next.js static export (`output: 'export'`, `trailingSlash: true`):

1. Next.js static export emits inline bootstrap `<script>` tags during prerendering, so enforcing `script-src 'self'` immediately without per-page hashes breaks hydration.
2. Manual Amplify Hosting zip deployments (`aws amplify create-deployment` / `start-deployment`) do **not** read `customHeaders` from `amplify.yml`; headers must be attached directly on the Amplify app resource (`aws amplify update-app --custom-headers`).

## Decision

1. Set the security headers directly on the Amplify Hosting app resource during deployment (never rely solely on `amplify.yml` for manual deployments), and mirror them in `amplify.yml` for Git-connected builds:
   - `X-Content-Type-Options: nosniff`
   - `Referrer-Policy: strict-origin-when-cross-origin`
   - `Permissions-Policy: microphone=(self)`
   - `Strict-Transport-Security: max-age=31536000; includeSubDomains`
   - `Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; font-src 'self' https://fonts.gstatic.com data:; img-src 'self' data:; media-src 'self' https://*.s3.ap-south-1.amazonaws.com; connect-src 'self' <API_ORIGIN> https://*.s3.ap-south-1.amazonaws.com; base-uri 'self'; frame-ancestors 'none'`
2. Enforce `"react/no-danger": "error"` in ESLint (`web/eslint.config.mjs`) so `dangerouslySetInnerHTML` cannot be introduced.

## Consequences

- Security headers apply consistently on manual and Git-connected Amplify deploys.
- `CSP` starts in **Report-Only** mode so inline Next.js bootstrap scripts work cleanly while violations remain observable; tightening to enforced CSP with script hashes is tracked as a post-L7 hardening step (L11).
- Audio playback (`media-src`) and presigned API/S3 calls (`connect-src`) are scoped to the Hoarfrost API origin and `*.s3.ap-south-1.amazonaws.com`.
