import type { RiskLevel } from "@/lib/api";

const CONFIG: Record<RiskLevel, { label: string; className: string; symbol: string }> = {
  HIGH: { label: "High frost risk", className: "risk-badge risk-high", symbol: "▲" },
  WATCH: { label: "Watch — stay ready", className: "risk-badge risk-watch", symbol: "◆" },
  LOW: { label: "Low risk", className: "risk-badge risk-low", symbol: "●" },
  INSUFFICIENT_DATA: {
    label: "Insufficient data",
    className: "risk-badge risk-unknown",
    symbol: "?",
  },
};

interface RiskBadgeProps {
  level: RiskLevel;
  label?: string;
}

export function RiskBadge({ level, label }: RiskBadgeProps) {
  const cfg = CONFIG[level];
  return (
    <span className={cfg.className}>
      <span aria-hidden="true">{cfg.symbol}</span>
      <span>{label ?? cfg.label}</span>
    </span>
  );
}
