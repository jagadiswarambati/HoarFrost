"use client";

import { useState } from "react";
import type { HistoryNight } from "@/lib/api";
import { formatShortNightDate } from "./HeatStrip";

export interface TrendChartProps {
  nights: HistoryNight[];
}

function fmtTemp(val: number | null): string {
  return val === null ? "—" : `${val.toFixed(1)} °C`;
}

export function TrendChart({ nights }: TrendChartProps) {
  const [showTable, setShowTable] = useState(false);

  const plottable = nights
    .map((night, idx) => ({ night, idx }))
    .filter((item): item is { night: HistoryNight & { ground_temp_c: number }; idx: number } => {
      return item.night.ground_temp_c !== null;
    });

  const thresholdC =
    nights.find((n) => n.threshold_c !== null && Number.isFinite(n.threshold_c))?.threshold_c ??
    null;

  const width = 640;
  const height = 230;
  const padL = 48;
  const padR = 20;
  const padT = 22;
  const padB = 36;
  const plotW = width - padL - padR;
  const plotH = height - padT - padB;

  const allTemps = plottable.map((p) => p.night.ground_temp_c);
  if (thresholdC !== null) allTemps.push(thresholdC);
  const minY = allTemps.length > 0 ? Math.floor(Math.min(...allTemps) - 1) : 0;
  const maxY = allTemps.length > 0 ? Math.ceil(Math.max(...allTemps) + 1) : 10;
  const spanY = Math.max(2, maxY - minY);

  const xFor = (idx: number) =>
    nights.length <= 1 ? padL + plotW / 2 : padL + (idx / (nights.length - 1)) * plotW;
  const yFor = (temp: number) => padT + ((maxY - temp) / spanY) * plotH;

  const linePoints = plottable
    .map((p) => `${xFor(p.idx).toFixed(1)},${yFor(p.night.ground_temp_c).toFixed(1)}`)
    .join(" ");
  const thresholdY = thresholdC !== null ? yFor(thresholdC) : null;
  const yTicks = [minY, Math.round((minY + maxY) / 2), maxY];

  const labelStep = nights.length > 10 ? 3 : nights.length > 6 ? 2 : 1;

  const tableEl = (
    <table className="numbers-table">
      <caption className="sr-only">Past nights ground temperature and action history</caption>
      <thead>
        <tr>
          <th scope="col">Night</th>
          <th scope="col">Level</th>
          <th scope="col">Min air 2 m</th>
          <th scope="col">Est. ground</th>
          <th scope="col">Threshold</th>
          <th scope="col">Source</th>
          <th scope="col">Actions</th>
        </tr>
      </thead>
      <tbody>
        {nights.map((n) => (
          <tr key={n.date}>
            <td>{formatShortNightDate(n.date)}</td>
            <td>{n.level}</td>
            <td>{fmtTemp(n.min_temp_c)}</td>
            <td>{fmtTemp(n.ground_temp_c)}</td>
            <td>{fmtTemp(n.threshold_c)}</td>
            <td>{n.data_source}</td>
            <td>
              {n.actions_done}/{n.actions_total}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );

  return (
    <section className="card" aria-labelledby="trend-chart-heading">
      <div className="badge-row" style={{ justifyContent: "space-between" }}>
        <h2 id="trend-chart-heading" className="section-heading" style={{ margin: 0 }}>
          Ground temperature vs threshold (°C)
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

      {plottable.length === 0 ? (
        <p className="muted-text">No numeric ground temperature values available to plot.</p>
      ) : (
        <div className="chart-wrap">
          <svg
            className="night-chart-svg"
            viewBox={`0 0 ${width} ${height}`}
            role="img"
            aria-label={`Ground temperature trend chart across ${nights.length} nights`}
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

            {yTicks.map((tick) => {
              const y = yFor(tick);
              return (
                <g key={tick}>
                  <line
                    x1={padL}
                    y1={y}
                    x2={padL + plotW}
                    y2={y}
                    stroke="var(--line)"
                    strokeWidth="1"
                  />
                  <text
                    x={padL - 8}
                    y={y + 4}
                    textAnchor="end"
                    fill="var(--muted)"
                    fontSize="11"
                    aria-hidden="true"
                  >
                    {tick}°C
                  </text>
                </g>
              );
            })}

            {plottable.length > 1 && (
              <polyline
                fill="none"
                stroke="var(--cold)"
                strokeWidth="2.5"
                strokeLinejoin="round"
                strokeLinecap="round"
                points={linePoints}
              />
            )}

            {plottable.map(({ night, idx }) => {
              const cx = xFor(idx);
              const cy = yFor(night.ground_temp_c);
              const isHigh = night.level === "HIGH";
              return (
                <g key={night.date}>
                  {isHigh ? (
                    <polygon
                      points={`${cx},${cy - 7} ${cx + 6.5},${cy + 5} ${cx - 6.5},${cy + 5}`}
                      fill="var(--high)"
                      stroke="var(--bg)"
                      strokeWidth="1.5"
                    />
                  ) : (
                    <circle
                      cx={cx}
                      cy={cy}
                      r={4}
                      fill={night.level === "WATCH" ? "var(--watch)" : "var(--ok)"}
                      stroke="var(--bg)"
                      strokeWidth="1.5"
                    />
                  )}
                </g>
              );
            })}

            {nights.map((night, idx) => {
              if (idx % labelStep !== 0 && idx !== nights.length - 1) return null;
              return (
                <text
                  key={night.date}
                  x={xFor(idx)}
                  y={height - 10}
                  textAnchor="middle"
                  fill="#b6c4d8"
                  fontSize="10"
                  aria-hidden="true"
                >
                  {formatShortNightDate(night.date).replace(/^[A-Za-z]+\s+/, "")}
                </text>
              );
            })}
          </svg>
        </div>
      )}

      {showTable ? (
        <div className="table-wrap" style={{ marginTop: "var(--sp-12)" }}>
          {tableEl}
        </div>
      ) : (
        <div className="sr-only">{tableEl}</div>
      )}
    </section>
  );
}
