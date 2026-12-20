"use client";

import { useState } from "react";
import type { HourlyPoint } from "@/lib/api";
import { formatIstHour, formatPercent, formatTemp, formatWind } from "@/lib/format";
import { estimateGroundTempC } from "@/lib/risk";

interface ChartRow {
  isoTime: string;
  hourLabel: string;
  temp2mC: number;
  cloudPct: number;
  windMs: number;
  groundC: number;
}

export interface NightChartProps {
  inputs: HourlyPoint[];
  thresholdC: number | null;
  fieldPosition: string;
}

export function NightChart({ inputs, thresholdC, fieldPosition }: NightChartProps) {
  const [showTable, setShowTable] = useState(false);
  const siteAdjustC = fieldPosition === "low_lying" ? 1.0 : 0.0;

  const rows: ChartRow[] = inputs
    .filter(
      (p): p is HourlyPoint & { temp_2m_c: number; cloud_cover_pct: number; wind_ms: number } =>
        p.temp_2m_c !== null && p.cloud_cover_pct !== null && p.wind_ms !== null
    )
    .map((p) => ({
      isoTime: p.time,
      hourLabel: formatIstHour(p.time),
      temp2mC: p.temp_2m_c,
      cloudPct: p.cloud_cover_pct,
      windMs: p.wind_ms,
      groundC: estimateGroundTempC(p.temp_2m_c, p.cloud_cover_pct, p.wind_ms, siteAdjustC),
    }));

  if (rows.length === 0) {
    return (
      <section className="card" aria-labelledby="night-chart-heading">
        <h2 id="night-chart-heading" className="section-heading">
          Hourly night chart (22:00–07:00 IST)
        </h2>
        <p className="muted-text">
          Hourly forecast points were incomplete, so no chart is drawn tonight.
        </p>
      </section>
    );
  }

  const width = 640;
  const height = 220;
  const padL = 48;
  const padR = 20;
  const padT = 20;
  const padB = 34;
  const plotW = width - padL - padR;
  const plotH = height - padT - padB;

  const allTemps = rows.map((r) => r.groundC);
  if (thresholdC !== null) allTemps.push(thresholdC);
  const minY = Math.floor(Math.min(...allTemps) - 1);
  const maxY = Math.ceil(Math.max(...allTemps) + 1);
  const spanY = Math.max(2, maxY - minY);

  const xFor = (idx: number) =>
    rows.length === 1 ? padL + plotW / 2 : padL + (idx / (rows.length - 1)) * plotW;
  const yFor = (temp: number) => padT + ((maxY - temp) / spanY) * plotH;

  const linePoints = rows
    .map((r, i) => `${xFor(i).toFixed(1)},${yFor(r.groundC).toFixed(1)}`)
    .join(" ");
  const thresholdY = thresholdC !== null ? yFor(thresholdC) : null;
  const yTicks = [minY, Math.round((minY + maxY) / 2), maxY];

  const tableEl = (
    <table className="numbers-table">
      <caption className="sr-only">
        Hourly estimated ground temperature from 22:00 to 07:00 IST
      </caption>
      <thead>
        <tr>
          <th scope="col">Hour (IST)</th>
          <th scope="col">Air 2 m</th>
          <th scope="col">Cloud</th>
          <th scope="col">Wind</th>
          <th scope="col">Est. ground</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <tr key={r.isoTime}>
            <td>{r.hourLabel}</td>
            <td>{formatTemp(r.temp2mC)}</td>
            <td>{formatPercent(r.cloudPct)}</td>
            <td>{formatWind(r.windMs)}</td>
            <td>{formatTemp(r.groundC)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );

  return (
    <section className="card" aria-labelledby="night-chart-heading">
      <div className="badge-row" style={{ justifyContent: "space-between" }}>
        <h2 id="night-chart-heading" className="section-heading" style={{ margin: 0 }}>
          Hourly ground estimate (IST)
        </h2>
        <button
          type="button"
          className="btn btn-secondary"
          aria-expanded={showTable}
          onClick={() => setShowTable((prev) => !prev)}
        >
          {showTable ? "Hide table" : "Show as table"}
        </button>
      </div>

      <div className="chart-wrap">
        <svg
          className="night-chart-svg"
          viewBox={`0 0 ${width} ${height}`}
          role="img"
          aria-label={`Hourly ground temperature line chart from ${rows[0].hourLabel} to ${rows[rows.length - 1].hourLabel} IST`}
        >
          {thresholdY !== null && (
            <>
              <rect
                x={padL}
                y={Math.max(padT, Math.min(padT + plotH, thresholdY))}
                width={plotW}
                height={Math.max(0, padT + plotH - Math.max(padT, thresholdY))}
                fill="var(--high)"
                fillOpacity="0.14"
              />
              <line
                x1={padL}
                y1={thresholdY}
                x2={padL + plotW}
                y2={thresholdY}
                stroke="var(--watch)"
                strokeWidth="2"
                strokeDasharray="6 4"
              />
              <text
                x={padL + plotW - 4}
                y={Math.max(padT + 12, thresholdY - 5)}
                textAnchor="end"
                fill="var(--watch)"
                fontSize="11"
                fontWeight="700"
              >
                Threshold {thresholdC?.toFixed(1)} °C
              </text>
            </>
          )}

          {yTicks.map((tick) => (
            <g key={tick}>
              <line
                x1={padL}
                y1={yFor(tick)}
                x2={padL + plotW}
                y2={yFor(tick)}
                stroke="var(--line)"
                strokeWidth="1"
              />
              <text
                x={padL - 8}
                y={yFor(tick) + 4}
                textAnchor="end"
                fill="var(--muted)"
                fontSize="11"
              >
                {tick}°C
              </text>
            </g>
          ))}

          <polyline fill="none" stroke="var(--cold)" strokeWidth="3" points={linePoints} />

          {rows.map((r, i) => (
            <g key={r.isoTime}>
              <circle
                cx={xFor(i)}
                cy={yFor(r.groundC)}
                r="4"
                fill={
                  thresholdC !== null && r.groundC <= thresholdC ? "var(--high)" : "var(--cold)"
                }
              />
              {(i === 0 || i === rows.length - 1 || i % 2 === 0) && (
                <text
                  x={xFor(i)}
                  y={height - 10}
                  textAnchor="middle"
                  fill="var(--muted)"
                  fontSize="11"
                >
                  {r.hourLabel}
                </text>
              )}
            </g>
          ))}
        </svg>
      </div>

      {/* Screen-reader table always mounted; only wrap with overflow-x when visible (E50) */}
      <div className={showTable ? "table-wrap" : "sr-only"}>{tableEl}</div>
    </section>
  );
}
