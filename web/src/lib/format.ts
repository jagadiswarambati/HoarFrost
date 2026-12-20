import type { Assessment } from "./api";

const istTimeFormatter = new Intl.DateTimeFormat("en-IN", {
  timeZone: "Asia/Kolkata",
  day: "2-digit",
  month: "short",
  hour: "2-digit",
  minute: "2-digit",
  hour12: true,
});

const istHourFormatter = new Intl.DateTimeFormat("en-IN", {
  timeZone: "Asia/Kolkata",
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
});

const istDateFormatter = new Intl.DateTimeFormat("en-IN", {
  timeZone: "Asia/Kolkata",
  weekday: "short",
  day: "numeric",
  month: "short",
});

export function formatIstHour(iso: string | null | undefined): string {
  if (!iso) return "—";
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return "—";
  return istHourFormatter.format(dt);
}

export function formatIstDateLabel(iso: string | null | undefined): string {
  if (!iso) return "Tonight";
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return "Tonight";
  return `Tonight, ${istDateFormatter.format(dt)}`;
}

export function formatIst(iso: string | null | undefined): string {
  if (!iso) return "Not available";
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return "Not available";
  return `${istTimeFormatter.format(dt)} IST`;
}

export function formatTemp(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return "Not available";
  }
  return `${value.toFixed(1)} °C`;
}

export function formatPercent(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return "Not available";
  }
  return `${Math.round(value)} %`;
}

export function formatWind(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return "Not available";
  }
  return `${value.toFixed(1)} m/s`;
}

export function buildWhySentence(assessment: Assessment): string {
  if (assessment.level === "INSUFFICIENT_DATA") {
    return `Only ${assessment.usable_hours} of 9 night hours had complete forecast values (minimum 6 required), so no frost risk is guessed tonight.`;
  }
  if (!assessment.cold_risk) {
    return `Air temperature stays warm enough across the night window (2 m temperature ${formatTemp(
      assessment.t_2m_c
    )}, estimated ground ${formatTemp(assessment.t_ground_c)}), so there is no cold risk tonight.`;
  }
  const marginText =
    assessment.margin_c !== null
      ? ` (${assessment.margin_c >= 0 ? "+" : ""}${assessment.margin_c.toFixed(
          1
        )} °C relative to threshold ${formatTemp(assessment.threshold_c)})`
      : "";
  return `At the coldest hour, 2 m air temperature is ${formatTemp(
    assessment.t_2m_c
  )}, cloud cover is ${formatPercent(assessment.cloud_pct)}, and wind is ${formatWind(
    assessment.wind_ms
  )}, giving an estimated ground temperature of ${formatTemp(assessment.t_ground_c)}${marginText}.`;
}
