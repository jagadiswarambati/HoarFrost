/**
 * Hero and home page UI strings (FR-13: Hindi strings flagged reviewed: false
 * until signed off by a fluent Hindi speaker).
 */
export const HOME_STRINGS = {
  reviewed: false,
  heroHeadlineEn: "Tonight's cold, handled before dusk.",
  heroHeadlineHi: "आज रात की ठंड की तैयारी, शाम ढलने से पहले।",
  heroValueEn:
    "Hoarfrost checks tonight's weather numbers for sensitive crops, calves, and charcoal heaters, then gives a plain evening alert and checklist — no login required.",
  honestyChip:
    "Heuristic estimate, not a validated agronomic model. The call is simulated in this app.",
  ctaEn: "Try the demo",
  ctaHi: "डेमो देखें",
  secondaryCta: "How it works",
  steps: [
    {
      title: "We read tonight's forecast",
      body: "Hourly 2 m temperature, cloud cover, wind, and dew point for the 22:00–07:00 IST night window.",
    },
    {
      title: "We explain the risk in numbers",
      body: "A transparent rule-based heuristic estimates ground cooling and compares it with your crop threshold.",
    },
    {
      title: "You get a voice alert and a checklist",
      body: "A simulated Hindi call with visible transcripts, plus ranked actions you can mark Done or Skip.",
    },
  ],
} as const;
