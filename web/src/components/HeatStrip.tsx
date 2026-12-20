import type { HistoryNight, RiskLevel } from "@/lib/api";

const LEVEL_META: Record<RiskLevel, { letter: string; icon: string; cls: string }> = {
  HIGH: { letter: "H", icon: "▲", cls: "heat-cell-high" },
  WATCH: { letter: "W", icon: "◆", cls: "heat-cell-watch" },
  LOW: { letter: "L", icon: "●", cls: "heat-cell-low" },
  INSUFFICIENT_DATA: { letter: "?", icon: "?", cls: "heat-cell-unknown" },
};

export function formatShortNightDate(isoDate: string): string {
  const dt = new Date(`${isoDate}T12:00:00+05:30`);
  if (Number.isNaN(dt.getTime())) return isoDate;
  const parts = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Asia/Kolkata",
    weekday: "short",
    day: "numeric",
    month: "short",
  }).formatToParts(dt);
  const weekday = parts.find((p) => p.type === "weekday")?.value ?? "";
  const day = parts.find((p) => p.type === "day")?.value ?? "";
  const month = parts.find((p) => p.type === "month")?.value ?? "";
  return `${weekday} ${day} ${month}`.trim();
}

export function buildCellAriaLabel(night: HistoryNight): string {
  const labelDate = formatShortNightDate(night.date);
  const tempText =
    night.min_temp_c !== null
      ? `minimum ${night.min_temp_c.toFixed(1)} °C`
      : "temperature unavailable";
  return `${labelDate}: ${night.level}, ${tempText}, ${night.data_source}`;
}

export interface HeatStripProps {
  nights: HistoryNight[];
}

export function HeatStrip({ nights }: HeatStripProps) {
  return (
    <section className="card" aria-labelledby="heat-strip-heading">
      <h2 id="heat-strip-heading" className="section-heading">
        Night-by-night risk strip
      </h2>
      <p className="muted-text" style={{ marginTop: 0 }}>
        H = HIGH (▲), W = WATCH (◆), L = LOW (●), ? = insufficient data.
      </p>
      <ol className="heat-strip" aria-label={`Risk history for ${nights.length} nights`}>
        {nights.map((night) => {
          const meta = LEVEL_META[night.level];
          const shortDate = formatShortNightDate(night.date);
          return (
            <li
              key={night.date}
              className={`heat-cell ${meta.cls}`}
              aria-label={buildCellAriaLabel(night)}
            >
              <span className="heat-cell-code" aria-hidden="true">
                {meta.icon} {meta.letter}
              </span>
              <span className="heat-cell-date" aria-hidden="true">
                {shortDate}
              </span>
              <span className="heat-cell-temp" aria-hidden="true">
                {night.min_temp_c !== null ? `${night.min_temp_c.toFixed(1)}°` : "—"}
              </span>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
