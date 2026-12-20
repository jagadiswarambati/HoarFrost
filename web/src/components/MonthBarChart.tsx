"use client";

import { useState } from "react";
import type { MonthlyFrostStat } from "@/lib/api";

const MONTH_SHORT = [
  "Jan",
  "Feb",
  "Mar",
  "Apr",
  "May",
  "Jun",
  "Jul",
  "Aug",
  "Sep",
  "Oct",
  "Nov",
  "Dec",
];

export function formatMonthLabel(monthKey: string): string {
  const parts = monthKey.split("-");
  if (parts.length !== 2) return monthKey;
  const idx = Number(parts[1]) - 1;
  return MONTH_SHORT[idx] ?? monthKey;
}

export function MonthBarChart({
  months,
  worstMonth,
}: {
  months: MonthlyFrostStat[];
  worstMonth: string | null;
}) {
  const [showTable, setShowTable] = useState(false);

  if (months.length === 0) {
    return (
      <section className="section-rule" aria-labelledby="month-chart-h">
        <h2 id="month-chart-h" className="section-heading">
          12-month frost nights
        </h2>
        <p className="muted-text">No historical monthly aggregates are available yet.</p>
      </section>
    );
  }

  const width = 680;
  const height = 240;
  const padL = 40;
  const padR = 16;
  const padT = 26;
  const padB = 42;
  const plotW = width - padL - padR;
  const plotH = height - padT - padB;

  const maxStack = Math.max(1, ...months.map((m) => m.nights_high + m.nights_watch));
  const stepW = plotW / months.length;
  const barW = Math.min(34, Math.max(14, stepW * 0.66));

  const tableEl = (
    <table className="numbers-table">
      <caption className="sr-only">
        Monthly count of HIGH and WATCH frost-risk nights and minimum temperatures
      </caption>
      <thead>
        <tr>
          <th scope="col">Month</th>
          <th scope="col">HIGH</th>
          <th scope="col">WATCH</th>
          <th scope="col">Coldest night</th>
          <th scope="col">Mean min ground</th>
        </tr>
      </thead>
      <tbody>
        {months.map((m) => (
          <tr key={m.month} className={m.month === worstMonth ? "row-worst" : undefined}>
            <td>
              {m.month}
              {m.month === worstMonth ? " (worst)" : ""}
            </td>
            <td className="num">{m.nights_high}</td>
            <td className="num">{m.nights_watch}</td>
            <td className="num">
              {m.coldest_c !== null
                ? `${m.coldest_c.toFixed(1)} °C${m.coldest_date ? ` (${m.coldest_date})` : ""}`
                : "—"}
            </td>
            <td className="num">
              {m.mean_min_ground_c !== null ? `${m.mean_min_ground_c.toFixed(1)} °C` : "—"}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );

  return (
    <section className="section-rule" aria-labelledby="month-chart-h">
      <div className="badge-row" style={{ justifyContent: "space-between" }}>
        <h2 id="month-chart-h" className="section-heading" style={{ margin: 0 }}>
          12-month HIGH and WATCH nights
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
      <p className="muted-text" style={{ marginTop: 0 }}>
        Solid brick/coral bars = HIGH risk nights; amber/ochre stacked segments = WATCH nights.
        Worst month is outlined.
      </p>

      <div className="chart-wrap">
        <svg
          className="bar-chart-svg"
          viewBox={`0 0 ${width} ${height}`}
          role="img"
          aria-label={`Monthly stacked bar chart of HIGH and WATCH frost nights across ${months.length} months`}
        >
          <line
            x1={padL}
            y1={padT + plotH}
            x2={padL + plotW}
            y2={padT + plotH}
            stroke="var(--line)"
            strokeWidth="1"
          />
          <line
            x1={padL}
            y1={padT}
            x2={padL + plotW}
            y2={padT}
            stroke="var(--line)"
            strokeWidth="1"
            strokeDasharray="3 4"
          />
          <text
            x={padL - 8}
            y={padT + 4}
            textAnchor="end"
            fill="var(--muted)"
            fontSize="11"
            aria-hidden="true"
          >
            {maxStack}
          </text>
          <text
            x={padL - 8}
            y={padT + plotH + 4}
            textAnchor="end"
            fill="var(--muted)"
            fontSize="11"
            aria-hidden="true"
          >
            0
          </text>

          {months.map((m, idx) => {
            const cx = padL + idx * stepW + stepW / 2;
            const x = cx - barW / 2;
            const highH = (m.nights_high / maxStack) * plotH;
            const watchH = (m.nights_watch / maxStack) * plotH;
            const highY = padT + plotH - highH;
            const watchY = highY - watchH;
            const total = m.nights_high + m.nights_watch;
            const isWorst = m.month === worstMonth && m.nights_high > 0;
            const label = `${formatMonthLabel(m.month)} ${m.month.slice(0, 4)}: ${m.nights_high} HIGH, ${m.nights_watch} WATCH`;

            return (
              <g key={m.month} role="img" tabIndex={0} aria-label={label}>
                {isWorst && (
                  <rect
                    x={x - 3}
                    y={Math.min(watchY, padT + plotH - 4) - 3}
                    width={barW + 6}
                    height={Math.max(4, highH + watchH) + 6}
                    fill="none"
                    stroke="var(--text)"
                    strokeWidth="1.5"
                    rx="2"
                  />
                )}
                {m.nights_high > 0 && (
                  <rect x={x} y={highY} width={barW} height={highH} fill="var(--high)" rx="2" />
                )}
                {m.nights_watch > 0 && (
                  <rect
                    x={x}
                    y={watchY}
                    width={barW}
                    height={watchH}
                    fill="var(--watch)"
                    fillOpacity="0.65"
                    rx="2"
                  />
                )}
                {total > 0 && (
                  <text
                    x={cx}
                    y={Math.max(12, watchY - 5)}
                    textAnchor="middle"
                    fill="var(--text)"
                    fontSize="11"
                    fontWeight="700"
                    aria-hidden="true"
                  >
                    {m.nights_high}/{total}
                  </text>
                )}
                <text
                  x={cx}
                  y={height - 20}
                  textAnchor="middle"
                  fill={isWorst ? "var(--text)" : "var(--muted)"}
                  fontSize="11"
                  fontWeight={isWorst ? "700" : "400"}
                  aria-hidden="true"
                >
                  {formatMonthLabel(m.month)}
                </text>
                <text
                  x={cx}
                  y={height - 6}
                  textAnchor="middle"
                  fill="var(--muted)"
                  fontSize="10"
                  aria-hidden="true"
                >
                  {m.month.slice(2, 4)}
                </text>
              </g>
            );
          })}
        </svg>
      </div>

      {showTable ? (
        <div className="table-wrap">{tableEl}</div>
      ) : (
        <div className="sr-only">{tableEl}</div>
      )}
    </section>
  );
}
