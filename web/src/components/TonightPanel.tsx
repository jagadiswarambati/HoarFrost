import type { RefObject } from "react";
import type { TonightResponse } from "@/lib/api";
import { buildWhySentence, formatIst, formatPercent, formatTemp, formatWind } from "@/lib/format";
import { RiskBadge } from "./RiskBadge";

interface TonightPanelProps {
  data: TonightResponse;
  headingRef?: RefObject<HTMLHeadingElement | null>;
}

const SOURCE_LABELS: Record<TonightResponse["data_source"], string> = {
  live: "Source: Live forecast",
  cache: "Source: Cached forecast (< 12 h)",
  replay: "Source: Replay fixture (not live)",
};

export function TonightPanel({ data, headingRef }: TonightPanelProps) {
  const { assessment } = data;
  const why = buildWhySentence(assessment);
  const sourceClass = data.data_source === "replay" ? "source-badge source-replay" : "source-badge";

  return (
    <section className="card" aria-labelledby="tonight-heading">
      <h2 id="tonight-heading" className="section-heading" ref={headingRef} tabIndex={-1}>
        Tonight&apos;s frost check
      </h2>

      <div className="badge-row">
        <RiskBadge level={assessment.level} />
        <span className={sourceClass}>{SOURCE_LABELS[data.data_source]}</span>
      </div>

      <p className="notice">
        Heuristic estimate, not a validated agronomic model; the evening call is simulated in this
        web app.
      </p>

      {data.warnings.map((warning) => (
        <p key={warning} className="warning-box" role="note">
          {warning}
        </p>
      ))}

      <p className="lead">{why}</p>

      <div className="table-wrap">
        <table className="numbers-table">
          <caption className="sr-only">
            Forecast numbers used by the frost risk heuristic for tonight&apos;s window in IST
          </caption>
          <tbody>
            <tr>
              <th scope="row">Cloud cover</th>
              <td>{formatPercent(assessment.cloud_pct)}</td>
            </tr>
            <tr>
              <th scope="row">Wind speed (10 m)</th>
              <td>{formatWind(assessment.wind_ms)}</td>
            </tr>
            <tr>
              <th scope="row">2 m air temperature</th>
              <td>{formatTemp(assessment.t_2m_c)}</td>
            </tr>
            <tr>
              <th scope="row">Estimated ground temperature</th>
              <td>{formatTemp(assessment.t_ground_c)}</td>
            </tr>
            <tr>
              <th scope="row">Crop threshold</th>
              <td>{formatTemp(assessment.threshold_c)}</td>
            </tr>
            <tr>
              <th scope="row">Margin above threshold</th>
              <td>{formatTemp(assessment.margin_c)}</td>
            </tr>
            <tr>
              <th scope="row">Night window (IST)</th>
              <td>
                {formatIst(data.window_start)} to {formatIst(data.window_end)}
              </td>
            </tr>
            <tr>
              <th scope="row">Usable hours</th>
              <td>{assessment.usable_hours} of 9</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  );
}
