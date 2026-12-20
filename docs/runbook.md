# Runbook — Hoarfrost (Layer 1 stub)

> Expanded in L11 with alarms, replay switching, and incident steps.

## Manual steps (cannot be automated in `template.yaml`)

1. **Amplify Hosting GitHub connection (H2, after L7):** connect the repo (`appRoot: web`) and set `NEXT_PUBLIC_API_BASE` to the stack `ApiUrl` output (build-time variable; changing it requires a rebuild).
2. **Amazon Transcribe subscription (W4 only, optional):** currently returns `SubscriptionRequiredException` in `ap-south-1` (see `docs/adr/0001-region.md`). Activate only if W4 is built.
3. **Amazon Bedrock model access (W6 only, optional):** verify console model access and `ON_DEMAND` vs `INFERENCE_PROFILE` invocation in `ap-south-1` only if W6 is built.
4. **AWS Builder Center tasks (H0/H7):** student verification, profile photo/bio, and submission post.

## Build & validate locally

```bash
sam validate --lint --region ap-south-1
sam build
python scripts/verify_rules.py
make check
```

## Deploy (manual approval required; use non-root profile)

```bash
sam deploy --profile hoarfrost --region ap-south-1 --stack-name hoarfrost \
  --capabilities CAPABILITY_IAM --resolve-s3 \
  --parameter-overrides StageName=prod AllowedOrigin=http://localhost:3000 BudgetLimitUsd=5 BudgetEmail=<your-email>
```

## Smoke check after deploy

```bash
python scripts/smoke.py --api <ApiUrl>
```

## Roll back

```bash
aws cloudformation delete-stack --stack-name hoarfrost --profile hoarfrost --region ap-south-1
```
