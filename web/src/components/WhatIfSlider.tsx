"use client";

import { useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Chip } from "@/components/ui/Chip";
import { Meter } from "@/components/ui/Meter";
import { classifyLevel, estimateGroundTempC, meterPositionPct } from "@/lib/risk";

export interface WhatIfSliderProps {
  baseTemp2mC: number;
  initialCloudPct: number;
  initialWindMs: number;
  thresholdC: number;
  fieldPosition: string;
}

export function WhatIfSlider({
  baseTemp2mC,
  initialCloudPct,
  initialWindMs,
  thresholdC,
  fieldPosition,
}: WhatIfSliderProps) {
  const [cloudPct, setCloudPct] = useState(Math.round(initialCloudPct));
  const [windMs, setWindMs] = useState(Number(initialWindMs.toFixed(1)));
  const siteAdjustC = fieldPosition === "low_lying" ? 1.0 : 0.0;

  const estGroundC = estimateGroundTempC(baseTemp2mC, cloudPct, windMs, siteAdjustC);
  const level = classifyLevel(estGroundC, thresholdC);
  const posPct = meterPositionPct(estGroundC, thresholdC);

  return (
    <section className="card" aria-labelledby="whatif-heading">
      <div className="badge-row" style={{ justifyContent: "space-between" }}>
        <h2 id="whatif-heading" className="section-heading" style={{ margin: 0 }}>
          What-if physics explorer
        </h2>
        <Chip tone="frost">Explore, not a forecast</Chip>
      </div>

      <p className="muted-text">
        Clear, calm nights get coldest. Move the sliders to see how cloud cover and wind shift the
        estimated ground temperature from {baseTemp2mC.toFixed(1)} °C air temperature.
      </p>

      <div className="slider-grid">
        <div className="field-group">
          <label htmlFor="whatif-cloud" className="field-label">
            Cloud cover: <strong>{cloudPct} %</strong>
          </label>
          <input
            id="whatif-cloud"
            type="range"
            min={0}
            max={100}
            step={5}
            value={cloudPct}
            className="range-input"
            onChange={(e) => setCloudPct(Number(e.target.value))}
          />
        </div>

        <div className="field-group">
          <label htmlFor="whatif-wind" className="field-label">
            Wind speed (10 m): <strong>{windMs.toFixed(1)} m/s</strong>
          </label>
          <input
            id="whatif-wind"
            type="range"
            min={0}
            max={8}
            step={0.1}
            value={windMs}
            className="range-input"
            onChange={(e) => setWindMs(Number(e.target.value))}
          />
        </div>
      </div>

      <div className="badge-row">
        <Badge level={level} />
        <span className="chip">Estimated ground: {estGroundC.toFixed(1)} °C</span>
        <span className="chip">Threshold: {thresholdC.toFixed(1)} °C</span>
      </div>

      <Meter
        level={level}
        positionPct={posPct}
        label={`What-if frost meter: ${level}, estimated ground ${estGroundC.toFixed(1)} degrees Celsius`}
      />
    </section>
  );
}
