# DEPLOY.md — Hoarfrost deployment guide (terminal first)

> **Goal:** deploy from your Git terminal, the same way you did your campus pilot. No GitHub-to-Amplify connection, no console clicking for deploys.
> **Everything below is one command per deploy:** `./scripts/deploy.sh backend` and `./scripts/deploy.sh web` (or `all`).
> The website (AWS console) is needed only **three times**, listed in section 0, and each has click-by-click steps.

Run every command in **Git Bash** (Windows) or a normal terminal (macOS/Linux), from the repo root (the folder that contains `template.yaml`).

---

## 0. The big picture (read this once)

```
 you (Git Bash)
   │
   ├─ git push ───────────────► GitHub   (history + CI checks only; CI never deploys)
   │
   ├─ ./scripts/deploy.sh backend ─► sam build ─► sam deploy ─► CloudFormation stack "hoarfrost"
   │                                              (API Gateway, Lambda, DynamoDB, S3, Scheduler, alarms, budget)
   │
   └─ ./scripts/deploy.sh web ─────► npm run build ─► zip ─► Amplify "manual deployment" ─► https://main.<id>.amplifyapp.com
```

**Why Amplify manual (zip) deployment:** it needs no GitHub connection and no OAuth token. Amplify supports it for static sites and **not** for server-side-rendered apps; Hoarfrost is a static export, so it fits. ([AWS docs](https://docs.aws.amazon.com/amplify/hosting/userguide/manual-deploys.md))

**The only times you open the AWS website:**

| # | When | What | Section |
| --- | --- | --- | --- |
| 1 | Before L0 (once) | Create an IAM user and an access key for the CLI | 2 |
| 2 | Only if you build W6 (Bedrock phrasing) and use an Anthropic model | Submit the one-time "first time use" form | 10.3 |
| 3 | Only if a CLI step fails | Fallback click-by-click for Amplify | 11 |

Everything else (create app, upload site, set headers, deploy API, check status, view logs, delete) is a command.

---

## 1. One-time tool install (before L0)

Install, then check each version prints. Official install pages: [AWS CLI v2](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html), [AWS SAM CLI](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html), [Docker Desktop](https://docs.docker.com/get-docker/), [Node.js 20+](https://nodejs.org), [Python 3.12](https://www.python.org/downloads/), [Git for Windows (includes Git Bash)](https://git-scm.com/download/win).

```bash
git --version
python --version        # 3.12.x   (on macOS/Linux use python3 --version)
node --version          # v20 or newer
npm --version
aws --version           # aws-cli/2.x
sam --version
docker --version
docker info             # must NOT print "Cannot connect to the Docker daemon"; start Docker Desktop first
curl --version
```

**Docker is needed** because `sam build --use-container` builds Linux ARM64 packages inside a container (RULES U-1). If you cannot run Docker, set `USE_CONTAINER=0` in `.deploy.env` and tell the agent to use `x86_64` in `template.yaml` (record an ADR).

**Windows note:** if a command ever shows a mangled path like `C:/Program Files/Git/health`, prefix that one command with `MSYS_NO_PATHCONV=1`.

---

## 2. AWS credentials (website, once, about 5 minutes)

Click path (labels can differ slightly as the console changes):

1. Sign in to the AWS console as the account owner. Top right, check the **Region** is the one you chose (default plan: **Asia Pacific (Mumbai) ap-south-1**).
2. Search bar → type **IAM** → open **IAM**.
3. Left menu **Users** → **Create user**.
4. User name: `hoarfrost-deployer`. Leave "Provide user access to the AWS Management Console" **unticked**. Click **Next**.
5. **Attach policies directly** → search `AdministratorAccess` → tick it → **Next** → **Create user**.
   *(A hackathon deploy user needs broad rights because SAM creates IAM roles, tables, buckets, schedules. The application's own roles stay least-privilege, RULES S-1.)*
6. Click the new user → tab **Security credentials** → **Create access key**.
7. Use case: **Command Line Interface (CLI)** → tick the confirmation → **Next** → **Create access key**.
8. Copy the **Access key ID** and **Secret access key** now (the secret is shown once). Click **Done**.

In Git Bash:

```bash
aws configure
# AWS Access Key ID:      <paste>
# AWS Secret Access Key:  <paste>
# Default region name:    ap-south-1        (or the region in docs/adr/0001-region.md)
# Default output format:  json

aws sts get-caller-identity
```

Expected: JSON with your 12-digit `Account` and an `Arn` ending in `user/hoarfrost-deployer`. If you see `InvalidClientTokenId` or `SignatureDoesNotMatch`, re-run `aws configure` and paste again with no spaces.

**Never** commit these keys or paste them into chat. They live in `~/.aws/credentials`, outside the repo.

**Billing safety (also H0):** in the console search **Billing and Cost Management** → **Budgets** → create a monthly cost budget with an email alert if you have not already. The stack also creates its own budget (parameter `BudgetLimitUsd`, default 5).

---

## 3. GitHub repository (terminal)

```bash
cd hoarfrost                      # your repo folder
git init -b main                  # skip if already a repo
git remote add origin https://github.com/<your-username>/hoarfrost.git
git add -A
git commit -m "chore(L0): add root documents"
git push -u origin main
```

Per layer, always: `git add -A && git commit -m "feat(Lx): <what>" && git push`. Commits must fall inside the event window (RULES P-5). CI runs on push; it checks code but **does not deploy** (deploys are yours, from the terminal).

---

## 4. Deployment files (L0 and L1 create these; this is their exact content)

The agent creates them in layers L0 and L1 from `PROMPT.md`. If you want to add them yourself, copy exactly.

### 4.1 `.gitignore` additions

```gitignore
.deploy.env
.customHttp.yml
site.zip
.aws-sam/
web/out/
web/.next/
node_modules/
```

### 4.2 `.deploy.env.example` (copy to `.deploy.env` and edit; `.deploy.env` is never committed)

```bash
REGION=ap-south-1
STACK=hoarfrost
BUDGET_EMAIL=you@example.com
BRANCH=main
APP_NAME=hoarfrost-web
USE_CONTAINER=1
# EXTRA_PARAMS=
```

```bash
cp .deploy.env.example .deploy.env
# now open .deploy.env and set REGION and BUDGET_EMAIL
```

### 4.3 `scripts/zip_site.py` (zips a folder without needing the `zip` command, which Git Bash lacks)

```python
"""Zip the contents of a folder so index.html sits at the top of the archive."""
import os
import sys
import zipfile


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: zip_site.py <folder> <output.zip>", file=sys.stderr)
        return 2
    src, dst = sys.argv[1], sys.argv[2]
    if not os.path.isfile(os.path.join(src, "index.html")):
        print(f"{src}/index.html not found: build the web app first", file=sys.stderr)
        return 1
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
        for root, _dirs, files in os.walk(src):
            for name in files:
                path = os.path.join(root, name)
                z.write(path, os.path.relpath(path, src).replace(os.sep, "/"))
    print(f"wrote {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

### 4.4 `scripts/deploy.sh`

```bash
#!/usr/bin/env bash
# Hoarfrost deploy helper. Usage: ./scripts/deploy.sh {check|init|backend|web|all|verify|status|logs|destroy}
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
ENV_FILE="$ROOT/.deploy.env"
if [ -f "$ENV_FILE" ]; then
  # shellcheck disable=SC1090
  . "$ENV_FILE"
fi

: "${STACK:=hoarfrost}"
: "${BRANCH:=main}"
: "${APP_NAME:=hoarfrost-web}"
: "${USE_CONTAINER:=1}"
: "${REGION:?Set REGION in .deploy.env (see docs/adr/0001-region.md)}"
: "${BUDGET_EMAIL:?Set BUDGET_EMAIL in .deploy.env}"
PY="$(command -v python3 || command -v python || true)"

say() { printf '\n==> %s\n' "$*"; }
die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
need() { command -v "$1" >/dev/null 2>&1 || die "'$1' not found. See DEPLOY.md section 1."; }
aws_() { aws --region "$REGION" "$@"; }

stack_output() {
  aws_ cloudformation describe-stacks --stack-name "$STACK" \
    --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text
}

load_amplify() {
  [ -n "${AMPLIFY_APP_ID:-}" ] || die "No AMPLIFY_APP_ID. Run: ./scripts/deploy.sh init"
  local domain
  domain="$(aws_ amplify get-app --app-id "$AMPLIFY_APP_ID" --query 'app.defaultDomain' --output text)"
  SITE_URL="https://$BRANCH.$domain"
}

cmd_check() {
  need aws; need sam; need git; need node; need npm; need curl
  [ -n "$PY" ] || die "python not found. See DEPLOY.md section 1."
  if [ "$USE_CONTAINER" = "1" ]; then
    need docker
    docker info >/dev/null 2>&1 || die "Docker is installed but not running. Start Docker Desktop."
  fi
  say "Who am I in AWS?"
  aws sts get-caller-identity --query '[Account,Arn]' --output text
  say "Region: $REGION   Stack: $STACK   Branch: $BRANCH"
  aws --version; sam --version; node --version
}

cmd_init() {
  touch "$ENV_FILE"
  if [ -z "${AMPLIFY_APP_ID:-}" ]; then
    say "Creating the Amplify app shell (manual deployment, no GitHub)"
    AMPLIFY_APP_ID="$(aws_ amplify create-app --name "$APP_NAME" --query 'app.appId' --output text)"
    echo "AMPLIFY_APP_ID=$AMPLIFY_APP_ID" >> "$ENV_FILE"
    aws_ amplify create-branch --app-id "$AMPLIFY_APP_ID" --branch-name "$BRANCH" >/dev/null
  else
    say "Amplify app already exists: $AMPLIFY_APP_ID"
  fi
  load_amplify
  echo "Site URL (use this as AllowedOrigin): $SITE_URL"
}

apply_headers() {
  # Security headers for the static site (RULES S-11). CSP is Report-Only on purpose.
  local api_host="*.execute-api.$REGION.amazonaws.com"
  local s3_host="*.s3.$REGION.amazonaws.com"
  cat > "$ROOT/.customHttp.yml" <<EOF
customHeaders:
  - pattern: '**/*'
    headers:
      - key: 'X-Content-Type-Options'
        value: 'nosniff'
      - key: 'Referrer-Policy'
        value: 'strict-origin-when-cross-origin'
      - key: 'Permissions-Policy'
        value: 'microphone=(self)'
      - key: 'Content-Security-Policy-Report-Only'
        value: "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self' data:; media-src 'self' blob: https://$s3_host; connect-src 'self' https://$api_host https://$s3_host"
EOF
  aws_ amplify update-app --app-id "$AMPLIFY_APP_ID" --custom-headers "$(cat "$ROOT/.customHttp.yml")" >/dev/null
}

cmd_backend() {
  load_amplify
  say "Validate template"
  sam validate --lint --region "$REGION"
  say "Build"
  if [ "$USE_CONTAINER" = "1" ]; then sam build --use-container; else sam build; fi
  say "Deploy stack $STACK to $REGION (AllowedOrigin=$SITE_URL)"
  # EXTRA_PARAMS is deliberately unquoted so several ParameterKey=...,ParameterValue=... can be given.
  # shellcheck disable=SC2086
  sam deploy --stack-name "$STACK" --region "$REGION" --resolve-s3 \
    --capabilities CAPABILITY_IAM --no-confirm-changeset --no-fail-on-empty-changeset \
    --parameter-overrides \
      "ParameterKey=AllowedOrigin,ParameterValue=$SITE_URL" \
      "ParameterKey=BudgetEmail,ParameterValue=$BUDGET_EMAIL" \
      ${EXTRA_PARAMS:-}
  say "Stack outputs"
  aws_ cloudformation describe-stacks --stack-name "$STACK" \
    --query 'Stacks[0].Outputs[].[OutputKey,OutputValue]' --output text
}

cmd_web() {
  load_amplify
  local api_url
  api_url="$(stack_output ApiUrl)"
  { [ -n "$api_url" ] && [ "$api_url" != "None" ]; } || die "ApiUrl missing. Deploy the backend first: ./scripts/deploy.sh backend"
  api_url="${api_url%/}"
  say "Applying security headers"
  apply_headers
  say "Building web with NEXT_PUBLIC_API_BASE=$api_url"
  ( cd web && npm ci && NEXT_PUBLIC_API_BASE="$api_url" NEXT_PUBLIC_COMMIT="$(git rev-parse --short HEAD)" npm run build )
  [ -f web/out/index.html ] || die "web/out/index.html missing. next.config must have output: 'export'."
  "$PY" scripts/zip_site.py web/out site.zip
  say "Creating Amplify deployment"
  local job_id zip_url
  read -r job_id zip_url < <(aws_ amplify create-deployment --app-id "$AMPLIFY_APP_ID" --branch-name "$BRANCH" \
    --query '[jobId,zipUploadUrl]' --output text)
  [ -n "$job_id" ] && [ -n "$zip_url" ] || die "create-deployment returned nothing"
  say "Uploading site.zip"
  curl -sS -f -X PUT -H "Content-Type: application/x-zip-compressed" --upload-file site.zip "$zip_url" -o /dev/null
  aws_ amplify start-deployment --app-id "$AMPLIFY_APP_ID" --branch-name "$BRANCH" --job-id "$job_id" >/dev/null
  local status="" i
  for i in $(seq 1 60); do
    status="$(aws_ amplify get-job --app-id "$AMPLIFY_APP_ID" --branch-name "$BRANCH" --job-id "$job_id" \
      --query 'job.summary.status' --output text)"
    echo "  [$i] deployment status: $status"
    case "$status" in
      SUCCEED) break ;;
      FAILED|CANCELLED) die "Amplify deployment $status. See DEPLOY.md section 12." ;;
    esac
    sleep 5
  done
  [ "$status" = "SUCCEED" ] || die "Timed out waiting for Amplify. Check status in section 12."
  rm -f site.zip
  say "Live site: $SITE_URL"
}

cmd_verify() {
  load_amplify
  local api_url out
  api_url="$(stack_output ApiUrl)"; api_url="${api_url%/}"
  say "API health"
  curl -sS -f "$api_url/health"; echo
  say "CORS for the site origin (expect an allow-origin line)"
  out="$(curl -sS -i -X OPTIONS "$api_url/health" -H "Origin: $SITE_URL" -H "Access-Control-Request-Method: GET")"
  echo "$out" | grep -i '^access-control-allow-origin' || die "No CORS header for $SITE_URL. AllowedOrigin mismatch?"
  say "CORS for a foreign origin (expect NO allow-origin for it)"
  out="$(curl -sS -i -X OPTIONS "$api_url/health" -H "Origin: https://evil.example" -H "Access-Control-Request-Method: GET")"
  if echo "$out" | grep -qi '^access-control-allow-origin: https://evil.example'; then die "CORS allows a foreign origin"; fi
  echo "ok: foreign origin not allowed"
  say "Site responds"
  curl -sS -o /dev/null -w "HTTP %{http_code}\n" "$SITE_URL/"
  say "Smoke ladder"
  "$PY" scripts/smoke.py --api "$api_url"
}

cmd_status() {
  load_amplify
  say "Stack"
  aws_ cloudformation describe-stacks --stack-name "$STACK" \
    --query 'Stacks[0].[StackName,StackStatus]' --output text
  aws_ cloudformation describe-stacks --stack-name "$STACK" \
    --query 'Stacks[0].Outputs[].[OutputKey,OutputValue]' --output text
  say "Site: $SITE_URL"
}

cmd_logs() {
  sam logs --stack-name "$STACK" --region "$REGION" --name "${1:-ApiFunction}" --tail
}

cmd_destroy() {
  load_amplify
  echo "This DELETES stack '$STACK' and the Amplify app '$AMPLIFY_APP_ID'."
  read -r -p "Type the stack name to confirm: " ans
  [ "$ans" = "$STACK" ] || die "Not confirmed."
  local bucket
  bucket="$(stack_output BucketName || true)"
  if [ -n "$bucket" ] && [ "$bucket" != "None" ]; then
    aws_ s3 rm "s3://$bucket" --recursive || true
  fi
  sam delete --stack-name "$STACK" --region "$REGION" --no-prompts
  aws_ amplify delete-app --app-id "$AMPLIFY_APP_ID" >/dev/null
  grep -v '^AMPLIFY_APP_ID=' "$ENV_FILE" > "$ENV_FILE.tmp" && mv "$ENV_FILE.tmp" "$ENV_FILE"
  say "Deleted."
}

case "${1:-}" in
  check) cmd_check ;;
  init) cmd_init ;;
  backend) cmd_backend ;;
  web) cmd_web ;;
  all) cmd_check; cmd_init; cmd_backend; cmd_web; cmd_verify ;;
  verify) cmd_verify ;;
  status) cmd_status ;;
  logs) shift; cmd_logs "${1:-ApiFunction}" ;;
  destroy) cmd_destroy ;;
  *) echo "usage: $0 {check|init|backend|web|all|verify|status|logs [FunctionName]|destroy}"; exit 2 ;;
esac
```

```bash
chmod +x scripts/deploy.sh
```

Add to the `Makefile` (L0): `deploy: ; ./scripts/deploy.sh all` and `deploy-backend: ; ./scripts/deploy.sh backend` and `deploy-web: ; ./scripts/deploy.sh web`.

### 4.5 What `template.yaml` must provide (L1 creates it; the script depends on these names)

| Item | Name | Why the script needs it |
| --- | --- | --- |
| Parameter | `AllowedOrigin` | Set from the Amplify site URL so CORS (API and S3) allows the site and `http://localhost:3000` only |
| Parameter | `BudgetEmail` | Budget alert address |
| Output | `ApiUrl` | The web build reads it as `NEXT_PUBLIC_API_BASE` |
| Output | `BucketName` | `destroy` empties it before deleting the stack |
| Functions | `ApiFunction`, `ScheduledFunction` | `logs`, W5 test invoke |

---

## 5. THE DEPLOYMENT CALENDAR: what to deploy, and after which layer

**Rule of thumb:** deploy after every layer that changes `template.yaml`, backend code or the web app, then run the smoke ladder. Layers that only add pure code and tests (L2, L3) need **no** deploy.

Legend: **B** = `./scripts/deploy.sh backend`, **W** = `./scripts/deploy.sh web`, **V** = `./scripts/deploy.sh verify` (health, CORS, site, smoke ladder).

| After layer | Deploy | Why | Then run |
| --- | --- | --- | --- |
| **H0, H1** (before L0) | none | Install tools, credentials, choose region (sections 1–2) | `./scripts/deploy.sh check` once `deploy.sh` exists |
| **L0** | none | Local scaffolding only | `make check` |
| **L1** | **`init`, then B** (first deploy, 3 to 8 minutes) | Creates the Amplify shell first so the real site URL is known and CORS is correct from day one, then deploys the empty API | `./scripts/deploy.sh verify` (S0, S1, S1b) |
| L2, L3 | none | Pure domain code | `make check` |
| **L4** | B (only if `template.yaml` or backend code changed; safe to skip) | Weather adapter and replay fixture are mostly local | smoke steps for L4 |
| **L5** | **B** | Routes, DynamoDB single table, IAM, TTL | `verify` (S2–S4) |
| **L6** | **B** | Polly and S3 permissions, audio keys | `verify` (S5) |
| **L7** | **B (only if backend changed), then W** (first web deploy) | The site goes live for the first time | `verify`, open the URL on your phone (S6) |
| **L8** | **B then W** | Confirm routes and UI | `verify` (S7) |
| **L9** | **B then W** | Live and replay modes | `verify` (S8) |
| **L10** | **B then W** | Livestock and heater modules | `verify` (S9) |
| **A1** | **W** | `/architecture` page and committed SVGs | open `<site>/architecture/` |
| **G1** (15:20) | none | Core readiness gate | ladder S0–S9 and S15 green on the live stack |
| W1 | W only if the UI shows results; otherwise none | Offline calibration script | local run |
| W2 | **B then W** | Group routes and view | `verify` (S10) |
| W3 | **B then W** | Question routes | `verify` (S11) |
| W4 | **B then W** | S3 CORS and presigned POST, Transcribe permissions | `verify` (S12), test on Chrome and an iPhone if possible |
| W5 | **B** | Scheduler, DLQ, alarm | section 10.2 (S13) |
| W6 | **B** with `EXTRA_PARAMS` | Bedrock permission on one model | section 10.3 (S14) |
| **16:00 freeze** | none | No new features | |
| **L11** | **B then W, plus a fresh-stack test** | Alarms, dashboard, audit fixes | section 13 |
| **L12** | **B then W (final)** | Release candidate matching the README | `verify`, then tag `v1.0.0` |
| **H7** (by 22:00) | none unless a bug is found | Submit the live URL | section 13 checklist |

**Do not skip the early deploy.** A deployed skeleton at L1 removes the biggest unknown (account, region, permissions) while you have hours left, not minutes.

---

## 6. FIRST DEPLOY (at L1), exact steps

```bash
# 0. once: config file
cp .deploy.env.example .deploy.env      # then edit REGION and BUDGET_EMAIL
chmod +x scripts/deploy.sh

# 1. tools, credentials, Docker
./scripts/deploy.sh check

# 2. create the Amplify app shell and learn the site URL
./scripts/deploy.sh init
#    prints: Site URL (use this as AllowedOrigin): https://main.<id>.amplifyapp.com
#    and saves AMPLIFY_APP_ID in .deploy.env

# 3. build and deploy the API stack (takes a few minutes the first time)
./scripts/deploy.sh backend

# 4. prove it works
./scripts/deploy.sh verify
```

What you should see at the end of step 3: a table of outputs including `ApiUrl`, `TableName`, `BucketName`. At step 4: `{"status":"ok", ...}`, an `access-control-allow-origin` line for your site, "foreign origin not allowed", and the smoke ladder table with S0, S1, S1b passing.

Commit what changed:

```bash
git add -A
git commit -m "feat(L1): deployed walking skeleton with quality gates"
git push
```

`.deploy.env` stays untracked.

---

## 7. DEPLOY THE WEBSITE (first at L7, then after each UI layer)

```bash
./scripts/deploy.sh web
```

What it does, so nothing is magic: sets security headers on the Amplify app; builds `web/` with `NEXT_PUBLIC_API_BASE` set to your API URL (this value is read **at build time**, so changing the API means rebuilding the web); zips `web/out`; asks Amplify for a deployment (`create-deployment`), uploads the zip to the returned URL, calls `start-deployment`, and polls `get-job` until `SUCCEED`. ([create-deployment](https://docs.aws.amazon.com/cli/latest/reference/amplify/create-deployment.html), [get-job statuses](https://docs.aws.amazon.com/cli/latest/reference/amplify/get-job.html))

Required web settings (L7 sets these; check them if pages 404 after deploy):

- `web/next.config.*` has `output: 'export'` and **`trailingSlash: true`**, so each page becomes `folder/index.html` and `/tonight/` and `/architecture/` load as plain static files on Amplify. Link to `/tonight/?hh=<id>` (with the trailing slash).
- The home page works with no login and no seeded data (judge path).

Manual check after deploy (replace the URL with the one printed):

```bash
SITE=https://main.<appId>.amplifyapp.com
curl -s -o /dev/null -w "%{http_code} /\n"            "$SITE/"
curl -s -o /dev/null -w "%{http_code} /tonight/\n"    "$SITE/tonight/"
curl -s -o /dev/null -w "%{http_code} /architecture/\n" "$SITE/architecture/"     # after A1
curl -sI "$SITE/" | grep -i 'x-content-type-options\|content-security-policy-report-only\|permissions-policy'
```

All three pages return `200`, and the header lines appear. Then open the site in a private window on your phone: the **Try the demo** button must work (30-second test).

---

## 8. REDEPLOY, ROLL BACK, LOGS, STATUS

```bash
./scripts/deploy.sh backend            # redeploy API after a backend/template change (no-op if nothing changed)
./scripts/deploy.sh web                # redeploy the site
./scripts/deploy.sh all                # everything in order, ends with verify
./scripts/deploy.sh status             # stack status, outputs, site URL
./scripts/deploy.sh logs               # live logs for ApiFunction (Ctrl+C to stop)
./scripts/deploy.sh logs ScheduledFunction
```

**Roll back the backend:** CloudFormation rolls back automatically if a deploy fails. To go back to an earlier good version after a successful bad deploy, check out the earlier commit and redeploy:

```bash
git log --oneline -10
git checkout <good-commit> -- template.yaml backend/
./scripts/deploy.sh backend
git checkout main -- template.yaml backend/     # when ready to return
```

**Roll back the site:** check out the earlier `web/` the same way and run `./scripts/deploy.sh web`.

---

## 9. VERIFY AFTER EVERY DEPLOY (copy this checklist)

- [ ] `./scripts/deploy.sh verify` ends with the ladder table all green.
- [ ] Open the live site in a private window on a phone and press **Try the demo**.
- [ ] Browser console shows no red errors, no CORS errors.
- [ ] `./scripts/deploy.sh status` shows `CREATE_COMPLETE` or `UPDATE_COMPLETE`.
- [ ] Commit and push the layer.

---

## 10. LAYER-SPECIFIC DEPLOY NOTES

### 10.1 W4 voice questions (the riskiest to deploy)

- The S3 bucket CORS (from `AllowedOrigin`) lets the browser upload with a presigned POST; if the upload fails in the browser with a CORS message, `./scripts/deploy.sh status` and check `AllowedOrigin` equals the exact site URL (https, no trailing slash).
- Test on Chrome (records `webm`) and, if you can, an iPhone (Safari records `mp4`). The app must pick a format with `MediaRecorder.isTypeSupported` and fall back to quick-question buttons.
- Transcribe is asynchronous; a wait of several seconds is normal (the app polls up to 45 s).

### 10.2 W5 scheduler (test without waiting for 4 PM)

```bash
FN=$(aws cloudformation describe-stack-resource --stack-name hoarfrost --region ap-south-1 \
  --logical-resource-id ScheduledFunction --query 'StackResourceDetail.PhysicalResourceId' --output text)
aws lambda invoke --region ap-south-1 --function-name "$FN" \
  --payload '{"kind":"4pm"}' --cli-binary-format raw-in-base64-out out.json
cat out.json
```

Use your own `--stack-name` and `--region`. Run it twice: the second run must create nothing new (idempotent). To see the schedules: console search **EventBridge** → left menu **Scheduler** → **Schedules** (expect 16:00 and 20:00, time zone Asia/Kolkata). The CLI equivalent is `aws scheduler list-schedules --region <region>`.

### 10.3 W6 Bedrock phrasing (one website step, only if you build W6)

Model access is now automatic for Bedrock's serverless models and the old Model access page is retired ([AWS announcement](https://aws.amazon.com/about-aws/whats-new/2025/10/amazon-bedrock-automatic-enablement-serverless-foundation-models)). **Anthropic models still need a one-time "first time use" form** before the first call ([Bedrock docs](https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html)).

Click path (only for an Anthropic model; other providers may need nothing, check the model's page):

1. Console search **Bedrock** → open **Amazon Bedrock**. Confirm the Region (top right) is the stack region.
2. Left menu **Model catalog**.
3. Open an **Anthropic** model card (or use **Playground** and select the model).
4. Choose **Submit use case details**, fill in the company or project name, website (use your repo URL) and a one-line use case ("Hindi phrasing of weather-based farm advice, verified by code"), then **Submit form**.
5. Access is granted immediately after a successful submission; if the first call says the form was not submitted, wait about 15 minutes and retry.

Find a model available in your region, then pass it to the stack:

```bash
aws bedrock list-foundation-models --region ap-south-1 --by-provider anthropic \
  --query 'modelSummaries[].modelId' --output text
```

If the region has no model you can use directly, Bedrock may require an inference-profile ID instead of a bare model ID; check the model's page in the console before choosing, and record the choice in an ADR. Then:

```bash
# in .deploy.env
EXTRA_PARAMS="ParameterKey=BedrockModelId,ParameterValue=<the model id you chose>"
./scripts/deploy.sh backend
```

(`BedrockModelId` is the template parameter W6 creates; empty means phrasing is off and the app uses templates.)

---

## 11. FALLBACK: DEPLOY THE WEBSITE BY CLICKING (only if the CLI upload fails)

1. Build locally: `cd web && npm ci && NEXT_PUBLIC_API_BASE=<ApiUrl> npm run build`, then `python scripts/zip_site.py web/out site.zip` from the repo root (`index.html` must be at the top of the zip).
2. Console search **Amplify** → open the app **hoarfrost-web** (created by `init`) → pick the branch **main** → **Deploy updates** (manual deployments show an upload option; drag and drop `site.zip`) → wait for **Deployed**.

If you prefer to make a fresh app by clicking: **Create new app** → **Deploy without Git** → **Next** → **App name** (`hoarfrost-web`) → **Branch name** (`main`) → choose **Drag and drop** → drop `site.zip` → **Save and deploy**. ([AWS docs](https://docs.aws.amazon.com/amplify/hosting/userguide/manual-deploys.md)) If you do this, copy the app ID from the Amplify URL or **App settings** into `AMPLIFY_APP_ID=` in `.deploy.env`, and re-run `./scripts/deploy.sh backend` so CORS matches the new URL.

Custom headers by clicking: Amplify app → **Hosting** → **Custom headers** → **Edit** → paste the contents of `.customHttp.yml` → **Save**, then redeploy the site. ([AWS docs](https://docs.aws.amazon.com/amplify/latest/userguide/setting-custom-headers.html))

---

## 12. TROUBLESHOOTING (symptom, cause, fix)

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `Unable to locate credentials` | `aws configure` not run | Section 2 |
| `AccessDenied` on `sam deploy` | Deployer lacks rights or wrong account | `aws sts get-caller-identity`; the user needs `AdministratorAccess` |
| `Docker is installed but not running` | Docker Desktop closed | Start it, then `docker info` |
| `Requires capabilities : [CAPABILITY_IAM]` | Flag missing | The script passes it; if you run `sam deploy` by hand, add `--capabilities CAPABILITY_IAM` (use `CAPABILITY_NAMED_IAM` only if you name IAM roles) |
| `Stack ... is in ROLLBACK_COMPLETE state and can not be updated` | A first deploy failed | Delete the failed stack with `sam delete --stack-name <stack> --region <region> --no-prompts`, fix the error, then deploy again |
| `No changes to deploy` | Nothing changed | Normal; the script uses `--no-fail-on-empty-changeset` |
| CORS error in the browser console | `AllowedOrigin` differs from the real site URL (http vs https, trailing slash, other branch) | `./scripts/deploy.sh status` shows the site URL; run `./scripts/deploy.sh backend` again |
| Site loads but data fails with "Failed to fetch" | Web built with the wrong `NEXT_PUBLIC_API_BASE` | Deploy the backend first, then `./scripts/deploy.sh web` |
| `/tonight/` returns 404 | `trailingSlash: true` missing | Set it in `next.config`, rebuild, `./scripts/deploy.sh web` |
| Old version still shows | Browser or CDN cache | Hard refresh (Ctrl+Shift+R) or a private window |
| `create-deployment` works but upload returns 403 | Upload URL expired (a short time) or wrong content type | Re-run `./scripts/deploy.sh web` (it requests a fresh URL) |
| `pydantic_core` import error in Lambda | Package built for the wrong architecture | Use `USE_CONTAINER=1` with Docker, or set `x86_64` in `template.yaml` |
| Polly `AccessDenied` or voice not found | IAM or region lacks the voice | Check the Polly neural region list and the Lambda role; app should show `audio_status: unavailable` meanwhile |
| Bedrock `ResourceNotFoundException` about use case details | First-time-use form not submitted | Section 10.3 |
| Git Bash turns `/something` into `C:/Program Files/Git/something` | MSYS path conversion | Prefix with `MSYS_NO_PATHCONV=1` |
| `sam: command not found` after install | New terminal needed | Close and reopen Git Bash |
| Amplify `FAILED` job | Bad zip layout | `index.html` must be at zip top level; re-run the script (it checks this) |

---

## 13. FINAL RELEASE DEPLOY AND CLEAN-STACK TEST (L11, L12, before 22:00)

```bash
# 1. final code on main, tests green locally
make check && bash scripts/preflight.sh

# 2. deploy to your real stack
./scripts/deploy.sh backend
./scripts/deploy.sh web
./scripts/deploy.sh verify

# 3. fresh-stack test: proves a stranger can deploy from your repo (RULES O-2)
mkdir -p /tmp/hf-fresh && cd /tmp/hf-fresh
git clone https://github.com/<your-username>/hoarfrost.git && cd hoarfrost
cp .deploy.env.example .deploy.env
#   edit .deploy.env: REGION, BUDGET_EMAIL, and a NEW name:  STACK=hoarfrost-fresh   APP_NAME=hoarfrost-fresh
./scripts/deploy.sh all
./scripts/deploy.sh destroy        # type hoarfrost-fresh to confirm; removes only the fresh copy
cd ~ && rm -rf /tmp/hf-fresh

# 4. tag the release
cd <your repo folder>
git tag v1.0.0 && git push origin v1.0.0
```

Put the **live site URL** (printed by `./scripts/deploy.sh status`) in the README and the submission form.

**Do not run `destroy` on the real stack until the results are announced:** judges may open your link days later. The monthly budget alarm protects your credits.

---

## 14. SECURITY CHECKLIST FOR DEPLOYMENT

- [ ] Access keys exist only in `~/.aws/credentials`; none in the repo (run `git log -p | grep -i "AKIA"` should print nothing).
- [ ] `.deploy.env` is in `.gitignore` and not committed (`git ls-files | grep deploy.env` prints only `.deploy.env.example`).
- [ ] `AllowedOrigin` is the Amplify URL, never `*`.
- [ ] Budget alarm exists (`BudgetEmail` set).
- [ ] After the event: deactivate or delete the access key (IAM → Users → `hoarfrost-deployer` → Security credentials).