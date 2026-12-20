const SAMPLE_SERIES = [
  { hour: "22:00", groundC: 0.4 },
  { hour: "23:00", groundC: -0.1 },
  { hour: "00:00", groundC: -0.5 },
  { hour: "01:00", groundC: -0.8 },
  { hour: "02:00", groundC: -1.1 },
  { hour: "03:00", groundC: -1.3 },
  { hour: "04:00", groundC: -1.4 },
  { hour: "05:00", groundC: -1.2 },
  { hour: "06:00", groundC: -0.9 },
];

/**
 * Single factual below-the-fold sample band (PROMPT_POLISH 3.4, no filler).
 * Numbers come directly from the bundled synthetic test fixture replay_sample_cold.json.
 */
export function SampleReadingBand() {
  const w = 520;
  const h = 150;
  const padL = 42;
  const padR = 16;
  const padT = 18;
  const padB = 26;
  const plotW = w - padL - padR;
  const plotH = h - padT - padB;
  const minY = -2.5;
  const maxY = 2.0;

  const xFor = (i: number) => padL + (i / (SAMPLE_SERIES.length - 1)) * plotW;
  const yFor = (t: number) => padT + ((maxY - t) / (maxY - minY)) * plotH;
  const points = SAMPLE_SERIES.map(
    (p, i) => `${xFor(i).toFixed(1)},${yFor(p.groundC).toFixed(1)}`
  ).join(" ");
  const threshY = yFor(1.0);

  return (
    <section className="sample-band" aria-labelledby="sample-reading-heading">
      <div className="sample-band-head">
        <div>
          <p className="eyebrow">Sample · Synthetic cold-night fixture</p>
          <h2 id="sample-reading-heading" className="section-heading">
            Frost likely at 04:00. Clear, calm nights cool fastest.
          </h2>
        </div>
        <span className="risk-badge risk-high">
          <span aria-hidden="true">▲</span>
          <span>HIGH</span>
        </span>
      </div>

      <div className="sample-band-grid">
        <div className="sample-numbers">
          <dl className="sample-dl">
            <div>
              <dt>Est. ground low</dt>
              <dd className="num">-1.4 °C</dd>
            </div>
            <div>
              <dt>Air temp (2 m)</dt>
              <dd className="num">2.4 °C</dd>
            </div>
            <div>
              <dt>Cloud · Wind</dt>
              <dd className="num">0 % · 0.3 m/s</dd>
            </div>
            <div>
              <dt>Sensitive crop threshold</dt>
              <dd className="num">1.0 °C</dd>
            </div>
          </dl>
        </div>

        <div className="chart-wrap">
          <svg
            className="mini-chart-svg"
            viewBox={`0 0 ${w} ${h}`}
            role="img"
            aria-label="Sample hourly ground temperature dropping to -1.4 degrees Celsius at 04:00 IST against 1.0 degree threshold"
          >
            <line
              x1={padL}
              y1={threshY}
              x2={padL + plotW}
              y2={threshY}
              stroke="var(--watch)"
              strokeWidth="1.5"
              strokeDasharray="5 4"
            />
            <text
              x={padL + plotW}
              y={threshY - 5}
              textAnchor="end"
              fill="var(--watch)"
              fontSize="11"
              fontWeight="700"
            >
              Threshold 1.0 °C
            </text>
            <polyline
              fill="none"
              stroke="var(--cold)"
              strokeWidth="2.5"
              strokeLinejoin="round"
              strokeLinecap="round"
              points={points}
            />
            {SAMPLE_SERIES.map((p, idx) => (
              <circle
                key={p.hour}
                cx={xFor(idx)}
                cy={yFor(p.groundC)}
                r={p.hour === "04:00" ? 4.5 : 3}
                fill={p.hour === "04:00" ? "var(--high)" : "var(--cold)"}
              />
            ))}
            <text x={padL} y={h - 6} fill="var(--muted)" fontSize="11" aria-hidden="true">
              22:00 IST
            </text>
            <text
              x={xFor(6)}
              y={h - 6}
              textAnchor="middle"
              fill="var(--high)"
              fontSize="11"
              fontWeight="700"
              aria-hidden="true"
            >
              04:00 (-1.4 °C)
            </text>
            <text
              x={padL + plotW}
              y={h - 6}
              textAnchor="end"
              fill="var(--muted)"
              fontSize="11"
              aria-hidden="true"
            >
              06:00
            </text>
          </svg>
        </div>
      </div>

      <p className="muted-text" style={{ marginBottom: 0 }}>
        Without cloud cover to trap outgoing heat or wind to mix warmer air down, soil radiates
        warmth into the clear night sky and freezes faster than 2 m air temperatures suggest.{" "}
        <a
          href="https://www.fao.org/4/y7223e/y7223e00.htm"
          target="_blank"
          rel="noopener noreferrer"
        >
          FAO Frost Protection Manual
        </a>
      </p>
    </section>
  );
}
