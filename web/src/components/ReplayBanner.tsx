import { formatReplayBanner, type ScenarioInfo } from "@/lib/api";

interface ReplayBannerProps {
  scenario: ScenarioInfo;
  compact?: boolean;
}

export function ReplayBanner({ scenario, compact = false }: ReplayBannerProps) {
  const text = formatReplayBanner(scenario);
  return (
    <div
      className={compact ? "replay-banner replay-banner-compact" : "replay-banner"}
      role="status"
      aria-live="polite"
    >
      <span className="replay-banner-icon" aria-hidden="true">
        &#x21BA;
      </span>
      <span className="replay-banner-body">
        <strong>{text}</strong>
        {!compact && scenario.label ? (
          <span className="replay-banner-note"> ({scenario.label})</span>
        ) : null}
      </span>
    </div>
  );
}
