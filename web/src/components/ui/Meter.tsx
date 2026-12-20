import type { RiskLevel } from "@/lib/api";

export interface MeterProps {
  level: RiskLevel;
  positionPct?: number;
  label: string;
}

const DEFAULT_POSITION: Record<RiskLevel, number> = {
  LOW: 16,
  WATCH: 50,
  HIGH: 84,
  INSUFFICIENT_DATA: 0,
};

export function Meter({ level, positionPct, label }: MeterProps) {
  const raw = positionPct ?? DEFAULT_POSITION[level];
  const clamped = Math.max(2, Math.min(98, raw));
  return (
    <div
      className="meter"
      role="meter"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={Math.round(clamped)}
    >
      <div className="meter-track" aria-hidden="true">
        <div className="meter-zone-low" />
        <div className="meter-zone-watch" />
        <div className="meter-zone-high" />
        {level !== "INSUFFICIENT_DATA" && (
          <div className="meter-marker" style={{ left: `${clamped}%` }} />
        )}
      </div>
      <div className="meter-scale" aria-hidden="true">
        <span>LOW</span>
        <span>WATCH</span>
        <span>HIGH</span>
      </div>
    </div>
  );
}
