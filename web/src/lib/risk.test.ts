import fs from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { classifyLevel, estimateGroundTempC, meterPositionPct } from "./risk";

interface GoldenFile {
  params: {
    rad_coeff_a_c: number;
    wind_scale_b_ms: number;
    watch_margin_c: number;
  };
  vectors: Array<{
    temp_2m_c: number;
    cloud_cover_pct: number;
    wind_ms: number;
    site_adjust_c: number;
    threshold_c: number;
    expected_t_ground_c: number;
    expected_level: "HIGH" | "WATCH" | "LOW";
  }>;
}

describe("risk.ts golden parity with Python domain engine (F2)", () => {
  it("matches all golden vectors within 0.01 °C and exact RiskLevel", () => {
    const goldenPath = path.resolve(__dirname, "../../../contracts/golden_risk_vectors.json");
    const data = JSON.parse(fs.readFileSync(goldenPath, "utf-8")) as GoldenFile;
    expect(data.vectors.length).toBeGreaterThanOrEqual(30);

    const params = {
      radCoeffAC: data.params.rad_coeff_a_c,
      windScaleBMs: data.params.wind_scale_b_ms,
      watchMarginC: data.params.watch_margin_c,
    };

    for (const v of data.vectors) {
      const actualTemp = estimateGroundTempC(
        v.temp_2m_c,
        v.cloud_cover_pct,
        v.wind_ms,
        v.site_adjust_c,
        params
      );
      expect(Math.abs(actualTemp - v.expected_t_ground_c)).toBeLessThanOrEqual(0.01);
      expect(classifyLevel(actualTemp, v.threshold_c, params.watchMarginC)).toBe(v.expected_level);
    }
  });

  it("maps frost-o-meter position monotonically colder -> higher percentage", () => {
    expect(meterPositionPct(-2.0, 1.0)).toBeGreaterThan(meterPositionPct(1.0, 1.0));
    expect(meterPositionPct(1.0, 1.0)).toBeGreaterThan(meterPositionPct(4.0, 1.0));
    expect(meterPositionPct(null, 1.0)).toBe(0);
  });
});
