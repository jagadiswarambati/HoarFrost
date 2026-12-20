"use client";

import { useState } from "react";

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
      <h1 className="hero-title">How Hoarfrost works</h1>
      <p className="lead">
        These diagrams reflect only the services, routes, and rules built in Hoarfrost today. They
        are generated from <code>ARCHITECTURE.md</code> so the site and documentation share one
        source of truth.
      </p>
      <p className="arch-meta">
        Last generated from <code>ARCHITECTURE.md</code> at <code>{data.generated_at_commit}</code>.
      </p>

      <nav className="card" aria-label="Architecture diagrams">
        <h2 className="section-heading">Table of contents</h2>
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
            <h2 id={`${anchorId}-h`} className="section-heading">
              {diagram.title}
            </h2>
            <p className="lead">{diagram.summary}</p>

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
    </div>
  );
}
