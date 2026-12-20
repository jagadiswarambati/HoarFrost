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
aws_() {
  if [ -n "${AWS_PROFILE:-}" ]; then
    aws --profile "$AWS_PROFILE" --region "$REGION" "$@"
  else
    aws --region "$REGION" "$@"
  fi
}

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
  aws_ sts get-caller-identity --query '[Account,Arn]' --output text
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
  local profile_args=()
  if [ -n "${AWS_PROFILE:-}" ]; then profile_args=(--profile "$AWS_PROFILE"); fi
  # EXTRA_PARAMS is deliberately unquoted so several ParameterKey=...,ParameterValue=... can be given.
  # shellcheck disable=SC2086
  sam deploy --stack-name "$STACK" --region "$REGION" "${profile_args[@]}" --resolve-s3 \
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
