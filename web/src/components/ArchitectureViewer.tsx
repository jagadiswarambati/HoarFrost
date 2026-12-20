"use client";

import { useState } from "react";
import buildMeta from "@/lib/buildMeta.json";

export interface ArchitectureDiagram {
  file: string;
  title: string;
  summary: string;
  steps: string[];
}

export interface ArchitectureIndex {
  architecture_sha256: string;
  generated_at_commit: string;
  renderer?: string;
  diagrams: ArchitectureDiagram[];
}

function toAnchorId(file: string): string {
  return `diagram-${file.replace(/\.svg$/i, "").replace(/[^a-zA-Z0-9_-]/g, "-")}`;
}

export function ArchitectureViewer({ data }: { data: ArchitectureIndex }) {
  const [failedFiles, setFailedFiles] = useState<Record<string, boolean>>({});

  function markFailed(file: string) {
    setFailedFiles((prev) => ({ ...prev, [file]: true }));
  }

  return (
    <div>
      <p className="eyebrow">Architecture</p>
      <h1 className="hero-title" style={{ fontSize: "clamp(1.75rem, 4vw, 2.75rem)" }}>
        System design and operating limits
      </h1>
      <p className="lead">
        This page documents only what is built and verified in Hoarfrost today. Planned AWS
        components are listed separately so reviewers can distinguish deployed code from roadmap.
      </p>
      <p className="arch-meta">
        Source: <code>ARCHITECTURE.md</code> at <code>{data.generated_at_commit}</code> ·{" "}
        <span className="num">{buildMeta.apiRoutes}</span> API routes ·{" "}
        <span className="num">{buildMeta.domainModules}</span> domain modules ·{" "}
        <span className="num">{buildMeta.backendTestFiles}</span> backend test files ·{" "}
        <span className="num">{buildMeta.webTestFiles}</span> web test files ·{" "}
        <span className="num">{buildMeta.adrCount}</span> ADRs.
      </p>

      <section className="arch-section" aria-labelledby="sec-about">
        <h2 id="sec-about" className="section-heading">
          1. About the project
        </h2>
        <p>
          Clear, calm winter nights in North and Central India cause rapid radiation cooling at
          ground level, dropping soil and leaf temperatures below the 2 m forecast air temperature.
          Hoarfrost helps farming households act before dusk by translating hourly forecast numbers
          into a plain-language evening checklist covering sensitive crops, young calves, and
          closed- room charcoal heaters.
        </p>
      </section>

      <section className="arch-section" aria-labelledby="sec-flow">
        <h2 id="sec-flow" className="section-heading">
          2. Evening workflow
        </h2>
        <ol className="actions-list">
          <li>
            <strong>Forecast fetch:</strong> Open-Meteo hourly forecast (
            <code>22:00–07:00 IST</code>) cached for 12 hours in <strong>DynamoDB</strong> to stay
            resilient and avoid redundant upstream calls.
          </li>
          <li>
            <strong>Risk estimate:</strong> Deterministic pure Python on <strong>AWS Lambda</strong>{" "}
            computes radiative cooling (
            <code>ΔT_rad = A × (1 − cloud/100) × max(0, 1 − wind/B)</code>) and ground temperature (
            <code>t_ground = t_2m − ΔT_rad − site_adjust</code>).
          </li>
          <li>
            <strong>Ranked actions:</strong> Extensible module registry selects frost, livestock
            (calf), and 8 PM heater actions from versioned JSON catalogs.
          </li>
          <li>
            <strong>Hindi voice alert:</strong> <strong>Amazon Polly</strong> (<code>Kajal</code>,
            neural <code>hi-IN</code>) synthesizes a plain-text simulated evening call cached by
            SHA-256 content hash in private <strong>Amazon S3</strong>, served via 15-minute
            presigned GET URLs.
          </li>
          <li>
            <strong>Closed loop:</strong> Each action transitions idempotently (<code>pending</code>{" "}
            to <code>done</code> or <code>skipped</code>) via conditional writes in{" "}
            <strong>DynamoDB</strong>.
          </li>
          <li>
            <strong>Historical analytics:</strong> Last 14 nights and 12-month aggregates recomputed
            from Open-Meteo Historical Archive API with per-month caching in{" "}
            <strong>DynamoDB</strong>.
          </li>
        </ol>
      </section>

      <section className="arch-section" aria-labelledby="sec-stack">
        <h2 id="sec-stack" className="section-heading">
          3. Tech stack and diagrams
        </h2>
        <p>
          Backend uses hexagonal boundaries: pure Pydantic domain rules (<code>domain/</code>),
          typed protocols (<code>ports/</code>), AWS/HTTP adapters (<code>adapters/</code>), and
          thin Powertools Lambda handlers (<code>handlers/</code>). API contracts are exported
          automatically to <code>docs/openapi.json</code> and TypeScript types in{" "}
          <code>web/src/api/schema.d.ts</code>.
        </p>

        <nav className="card" aria-label="Architecture diagrams">
          <h3 className="sub-heading">Diagrams</h3>
          <ol className="actions-list">
            {data.diagrams.map((diagram) => (
              <li key={diagram.file}>
                <a href={`#${toAnchorId(diagram.file)}`}>{diagram.title}</a>
              </li>
            ))}
          </ol>
        </nav>

        {data.diagrams.map((diagram) => {
          const anchorId = toAnchorId(diagram.file);
          const failed = Boolean(failedFiles[diagram.file]);
          return (
            <section
              key={diagram.file}
              id={anchorId}
              className="card"
              aria-labelledby={`${anchorId}-h`}
            >
              <h3 id={`${anchorId}-h`} className="sub-heading">
                {diagram.title}
              </h3>
              <p className="muted-text">{diagram.summary}</p>

              {failed ? (
                <div className="warning-box" role="note">
                  Diagram image could not load; showing the text version below.
                </div>
              ) : (
                <div
                  className="diagram-scroll"
                  role="region"
                  aria-label={`${diagram.title} diagram`}
                  // Scrollable diagram container must be keyboard focusable (WCAG 2.1.1, E38).
                  // eslint-disable-next-line jsx-a11y/no-noninteractive-tabindex
                  tabIndex={0}
                >
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={`/architecture/${diagram.file}`}
                    alt={diagram.summary}
                    className="diagram-img"
                    onError={() => markFailed(diagram.file)}
                  />
                </div>
              )}

              <details className="text-version" open={failed ? true : undefined}>
                <summary className="text-version-summary">Text version</summary>
                <ol className="actions-list">
                  {diagram.steps.map((step) => (
                    <li key={step}>{step}</li>
                  ))}
                </ol>
              </details>
            </section>
          );
        })}
      </section>

      <section className="arch-section" aria-labelledby="sec-aws">
        <h2 id="sec-aws" className="section-heading">
          4. How AWS is used
        </h2>
        <div className="arch-two-col">
          <div>
            <h3 className="sub-heading">AWS open source</h3>
            <ul className="actions-list">
              <li>AWS SAM (template and local validation/deploy)</li>
              <li>AWS Lambda Powertools for Python (resolver, OpenAPI, logger, metrics)</li>
              <li>AWS SDK for Python (boto3)</li>
              <li>AWS CLI v2</li>
            </ul>
          </div>
          <div>
            <h3 className="sub-heading">Built AWS services (ap-south-1)</h3>
            <ul className="actions-list">
              <li>API Gateway HTTP API (CORS + throttling)</li>
              <li>AWS Lambda (Python 3.12, x86_64, active X-Ray tracing)</li>
              <li>Amazon DynamoDB (single-table, on-demand, SSE, TTL checked on read)</li>
              <li>Amazon S3 (private, SSE, TLS-only, 1d/7d lifecycle rules)</li>
              <li>Amazon Polly (Kajal hi-IN neural voice, cached MP3)</li>
              <li>CloudFormation, CloudWatch Logs (14-day retention), AWS Budgets, IAM</li>
              <li>Amplify Hosting (static export target; quota tracked in H2)</li>
            </ul>
          </div>
        </div>
        <div className="warning-box" role="note" style={{ marginTop: "var(--sp-16)" }}>
          <strong>Planned (not deployed today):</strong> EventBridge Scheduler (16:00/20:00 IST
          automated runs), Amazon Transcribe (returned <code>SubscriptionRequiredException</code> in
          this account), Amazon Bedrock phrasing layer, and Amazon Cognito JWT authentication.
        </div>
      </section>

      <section className="arch-section" aria-labelledby="sec-wa">
        <h2 id="sec-wa" className="section-heading">
          5. Well-Architected summary
        </h2>
        <ul className="actions-list">
          <li>
            <strong>Operational Excellence:</strong> Automated rule verification (
            <code>verify_rules.py</code>), OpenAPI drift checks, smoke ladder <code>S0–S21</code>,
            and architecture hash guards keep docs and code aligned.
          </li>
          <li>
            <strong>Security:</strong> Least-privilege IAM scoped to table ARN and{" "}
            <code>audio/*</code> prefix, strict Pydantic validation with 256 KB cap, non-PII logs
            using SHA-256 household references, and untrusted LLM output verification.
          </li>
          <li>
            <strong>Reliability:</strong> Bounded retries with backoff, 12-hour forecast cache,
            monthly archive cache, Polly text-only fallback, and idempotent conditional writes.
          </li>
          <li>
            <strong>Performance Efficiency:</strong> Static Next.js export, WebP hero images under
            200 KB, code-split routes, and minimal zero-library hand-written SVG charts.
          </li>
          <li>
            <strong>Cost Optimisation:</strong> Scale-to-zero serverless, on-demand DynamoDB with
            TTL, content-addressed Polly MP3 caching, 14-day log retention, and USD 5 budget alarm.
          </li>
          <li>
            <strong>Sustainability:</strong> Single-region deployment (<code>ap-south-1</code>),
            cached forecasts and audio, finite single-pass hero slideshow, and Save-Data respect.
          </li>
        </ul>
      </section>

      <section className="arch-section" aria-labelledby="sec-learn">
        <h2 id="sec-learn" className="section-heading">
          6. Learning and growth
        </h2>
        <p>
          Building under strict contract-first and honesty checks reinforced keeping domain math
          isolated from AWS SDKs, checking DynamoDB TTL expiry explicitly on reads, verifying real
          service availability in-region before designing around it, and designing charts and
          navigation for keyboard and screen-reader users from day one.
        </p>
      </section>

      <section className="arch-section" aria-labelledby="sec-limits">
        <h2 id="sec-limits" className="section-heading">
          7. Honesty and limits
        </h2>
        <ul className="actions-list">
          <li>Frost risk comes from a transparent heuristic, not a validated agronomic model.</li>
          <li>Voice alerts are simulated calls inside this web app, not real telephony.</li>
          <li>
            Past nights and 12-month analytics are recomputed from Open-Meteo model data, not local
            field sensor readings.
          </li>
          <li>
            Hindi copy and 6 of 9 crop notes remain flagged <code>reviewed: false</code> /{" "}
            <code>unreviewed</code> pending fluent speaker and agronomic review.
          </li>
          <li>
            Local Ollama support runs directly from the user&apos;s browser to localhost only.
          </li>
          <li>
            <code>/signup/</code> and <code>/login/</code> are demo-mode pages only — not real
            authentication or security.
          </li>
        </ul>
      </section>
    </div>
  );
}
