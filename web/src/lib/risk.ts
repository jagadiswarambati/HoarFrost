import type { RiskLevel } from "./api";

export interface RiskParams {
  radCoeffAC: number;
  windScaleBMs: number;
  watchMarginC: number;
}

export const DEFAULT_RISK_PARAMS: RiskParams = {
  radCoeffAC: 3.0,
  windScaleBMs: 4.0,
  watchMarginC: 1.5,
};

export const MAX_SITE_ADJUST_C = 2.0;

export function radiativeCoolingC(
  cloudCoverPct: number,
  windMs: number,
  params: RiskParams = DEFAULT_RISK_PARAMS
): number {
  const cloudFactor = Math.max(0.0, Math.min(1.0, 1.0 - cloudCoverPct / 100.0));
  const windFactor = Math.max(0.0, 1.0 - windMs / params.windScaleBMs);
  return params.radCoeffAC * cloudFactor * windFactor;
}

export function estimateGroundTempC(
  temp2mC: number,
  cloudCoverPct: number,
  windMs: number,
  siteAdjustC = 0.0,
  params: RiskParams = DEFAULT_RISK_PARAMS
): number {
  const boundedSite = Math.max(0.0, Math.min(MAX_SITE_ADJUST_C, siteAdjustC));
  return temp2mC - radiativeCoolingC(cloudCoverPct, windMs, params) - boundedSite;
}

export function classifyLevel(
  tGroundC: number,
  thresholdC: number,
  watchMarginC: number = DEFAULT_RISK_PARAMS.watchMarginC
): RiskLevel {
  if (tGroundC <= thresholdC) return "HIGH";
  if (tGroundC <= thresholdC + watchMarginC) return "WATCH";
  return "LOW";
}

/**
 * Map ground temperature relative to crop threshold onto a 0..100 meter scale
 * (0 = very safe/warm, 33 = LOW/WATCH boundary, 67 = WATCH/HIGH boundary, 100 = very cold).
 */
export function meterPositionPct(tGroundC: number | null, thresholdC: number | null): number {
  if (tGroundC === null || thresholdC === null) return 0;
  const margin = tGroundC - thresholdC;
  // Map margin +4.5 °C -> 5%, +1.5 °C -> 33%, 0.0 °C -> 67%, -3.0 °C -> 95%
  const raw = 67 - (margin / 4.5) * 62;
  return Math.max(3, Math.min(97, raw));
}
