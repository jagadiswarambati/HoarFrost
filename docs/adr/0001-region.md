# ADR-0001: Deployment region (`ap-south-1`) and optional service deferral

- **Status:** Accepted (with documented A-7 exception for deferred optional wow layers W4 and W6)
- **Date:** 2026-12-20
- **Deciders:** Product owner, lead engineer (Human Gate H1)

## Context

`RULES.md` A-7 requires the AWS region to be parameterised and states:

> Use `ap-south-1` only if Polly Kajal (`hi-IN`, neural), Transcribe `hi-IN` and the chosen Bedrock model are all available there. Record the decision in `docs/adr/0001-region.md`.

On 2026-12-20 we ran read-only AWS CLI checks against `ap-south-1` using the non-root IAM profile `hoarfrost` (no account IDs stored in the repo per `RULES.md` §11 / E31):

| Service | Check performed | Result in `ap-south-1` |
| --- | --- | --- |
| Amazon Polly | `polly describe-voices --include-additional-language-codes --language-code hi-IN` and `--engine neural` query for `Kajal` | **Available.** `Id: Kajal`, `LanguageCode: en-IN`, `AdditionalLanguageCodes: ["hi-IN"]`, `SupportedEngines: ["neural"]`. (Note: filtering by `--language-code hi-IN` *without* `--include-additional-language-codes` returns `[]` because Kajal's primary code is `en-IN`.) |
| Amazon Transcribe | `transcribe list-transcription-jobs --max-results 1` | **NOT currently available on this account.** Returned `SubscriptionRequiredException: The AWS Access Key Id needs a subscription for the service`. |
| Amazon Bedrock | `bedrock list-foundation-models --by-output-modality TEXT` (active status) | **Catalog visible; invocation access NOT verified.** Active text models listed include `amazon.nova-micro-v1:0`, `amazon.nova-lite-v1:0`, `amazon.nova-pro-v1:0`, and `anthropic.claude-haiku-4-5-20251001-v1:0` (`INFERENCE_PROFILE`), plus `mistral.mistral-large-2402-v1:0`, `qwen.qwen3-coder-30b-a3b-v1:0`, `nvidia.nemotron-nano-12b-v2`, and `openai.gpt-oss-120b-1:0` (`ON_DEMAND`). Console model access / runtime invocation has not been verified. |

Core layers **L0–L10** require only API Gateway HTTP API, Lambda, DynamoDB, S3, CloudWatch/X-Ray, Budgets, and Polly (L6). Transcribe (`W4` voice questions) and Bedrock (`W6` LLM phrasing) are **optional wow layers** (`PROMPT.md` §3–4, `ARCHITECTURE.md` dashed boxes).

## Decision

1. Use **`ap-south-1`** (Mumbai) as the deployment region (parameterised via SAM/CLI `--region`, never hard-coded in code or `template.yaml`).
2. Document **Polly Kajal (`hi-IN`, neural)** as verified available in `ap-south-1` (adapters in L6 must pass `VoiceId="Kajal"`, `Engine="neural"`, `LanguageCode="hi-IN"`).
3. **Do NOT claim Transcribe is available.** **Defer optional wow layer W4** until the account Transcribe subscription is activated and `hi-IN` transcription is verified.
4. **Defer Bedrock model-access and invocation verification until optional wow layer W6** is actually selected (before then, no Bedrock IAM permissions or model IDs are configured).

## Consequences

- **Core path unblocked:** L1–L10 and A1 can deploy in `ap-south-1` close to Indian users, keeping single-region simplicity (`RULES.md` U-2) and verified Hindi neural TTS (Polly Kajal).
- **Honest A-7 exception:** Strictly speaking, A-7 required confirming all three services up front. Because W4 and W6 are optional wow layers and may not be built under the hackathon clock (`PROMPT.md` §3–4), we defer those two checks here rather than blocking the core stack or fabricating availability.
- **Re-entry criteria:** Before starting W4, verify Transcribe `SubscriptionRequiredException` is resolved and `hi-IN` works in `ap-south-1`. Before starting W6, confirm model access and invocation mode (`ON_DEMAND` vs `INFERENCE_PROFILE`) in `ap-south-1`.
