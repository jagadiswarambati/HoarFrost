import type { ModuleResult } from "@/lib/api";
import { RiskBadge } from "./RiskBadge";

const MODULE_TITLES: Record<string, string> = {
  frost: "Frost protection",
  livestock: "Livestock cold care",
  heater: "Heater safety (8 PM)",
};

const LEVEL_LABELS: Record<string, string> = {
  HIGH: "Action needed",
  WATCH: "Watch",
  LOW: "Low risk",
  INSUFFICIENT_DATA: "Not enough data",
};

export function ModuleCard({ module }: { module: ModuleResult }) {
  const title = MODULE_TITLES[module.name] ?? module.name;
  const headingId = `module-heading-${module.name}`;
  const badgeLabel = module.name === "frost" ? undefined : LEVEL_LABELS[module.level];

  return (
    <section className="card" aria-labelledby={headingId}>
      <div className="badge-row">
        <h2 id={headingId} className="section-heading">
          {title}
        </h2>
        <RiskBadge level={module.level} label={badgeLabel} />
      </div>

      <p className="lead">{module.reason}</p>

      {module.actions.length > 0 && (
        <ol className="actions-list">
          {module.actions.map((action) => (
            <li key={action.id}>
              <p lang="hi" className="module-action-text">
                {action.text_hi}
              </p>
              <p lang="en" className="module-action-sub">
                {action.text_en}
              </p>
              {action.source && action.source.startsWith("https://") && (
                <p className="module-action-sub">
                  Source:{" "}
                  <a href={action.source} target="_blank" rel="noopener noreferrer">
                    {action.source.replace(/^https?:\/\//, "").split("/")[0]}
                  </a>
                </p>
              )}
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
