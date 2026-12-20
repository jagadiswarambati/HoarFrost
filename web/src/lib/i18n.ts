/**
 * Home and Past-Trends UI strings (FR-13: Hindi strings flagged reviewed: false
 * until signed off by a fluent Hindi speaker).
 */
export const HOME_STRINGS = {
  reviewed: false,
  heroHeadlineEn: "Know tonight's frost risk before dusk.",
  heroHeadlineHi: "शाम ढलने से पहले जानें आज रात पाले का खतरा।",
  heroValueEn:
    "Hoarfrost checks tonight's forecast against crop, calf, and heater thresholds, then prepares a Hindi voice alert and checklist without login.",
  heuristicNote: "Heuristic estimate, not a validated agronomic model. Calls are simulated in-app.",
  ctaEn: "Try the demo",
  loginLinkEn: "Log in",
} as const;

export const TRENDS_STRINGS = {
  reviewed: false,
  honestyNotice:
    "Recomputed from model data with the same rules used tonight, not sensor readings.",
  summaryEn: (highCount: number, total: number, coldestTemp: string, coldestDate: string) =>
    `${highCount} nights reached frost risk in the last ${total} days; the coldest was ${coldestTemp} on ${coldestDate}.`,
  summaryEnNoCold: (highCount: number, total: number) =>
    `${highCount} nights reached frost risk in the last ${total} days; temperature data was incomplete.`,
  summaryHi: (highCount: number, total: number, coldestTemp: string, coldestDate: string) =>
    `पिछले ${total} दिनों में ${highCount} रातों में पाले का खतरा रहा; सबसे कम तापमान ${coldestDate} को ${coldestTemp} था।`,
  summaryHiNoCold: (highCount: number, total: number) =>
    `पिछले ${total} दिनों में ${highCount} रातों में पाले का खतरा रहा; तापमान डेटा अधूरा था।`,
} as const;
