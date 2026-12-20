import type { TonightResponse } from "@/lib/api";
import { formatTemp } from "@/lib/format";

export function ShareWhatsApp({ data }: { data: TonightResponse }) {
  const level = data.assessment.level;
  const minT = formatTemp(data.assessment.t_ground_c ?? data.assessment.t_2m_c);
  const topAction = data.advice.actions[0]?.text_en ?? "Check tonight's cold-night plan.";
  const shareUrl = typeof window !== "undefined" ? window.location.href : "";
  const summary = [
    `Hoarfrost alert (${data.data_source}): ${level}`,
    `Ground estimate: ${minT}`,
    `Top action: ${topAction}`,
    shareUrl ? `View: ${shareUrl}` : "",
  ]
    .filter(Boolean)
    .join(" | ");
  const href = `https://wa.me/?text=${encodeURIComponent(summary)}`;

  return (
    <a className="btn btn-secondary" href={href} target="_blank" rel="noopener noreferrer">
      Share on WhatsApp
    </a>
  );
}
