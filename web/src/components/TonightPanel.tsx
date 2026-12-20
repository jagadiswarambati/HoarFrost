import Link from "next/link";
import type { RefObject } from "react";
import type { HouseholdProfile, TonightResponse } from "@/lib/api";
import {
  buildWhySentence,
  formatIst,
  formatIstDateLabel,
  formatPercent,
  formatTemp,
  formatWind,
} from "@/lib/format";
import { meterPositionPct } from "@/lib/risk";
import { Meter } from "@/components/ui/Meter";
import { RiskBadge } from "./RiskBadge";
import { ShareWhatsApp } from "./ShareWhatsApp";

interface TonightPanelProps {
  data: TonightResponse;
  profile?: HouseholdProfile;
  headingRef?: RefObject<HTMLHeadingElement | null>;
}

const SOURCE_LABELS: Record<TonightResponse["data_source"], string> = {
  live: "Source: Live forecast",
  cache: "Source: Cached forecast (< 12 h)",
  replay: "Source: Replay fixture (not live)",
};

const LEVEL_HI: Record<TonightResponse["assessment"]["level"], string> = {
  HIGH: "पाला का खतरा: ज़्यादा",
  WATCH: "पाला का खतरा: सतर्क रहें",
  LOW: "पाला का खतरा: कम",
  INSUFFICIENT_DATA: "डेटा पर्याप्त नहीं",
};

export function TonightPanel({ data, profile, headingRef }: TonightPanelProps) {
  const { assessment } = data;
  const why = buildWhySentence(assessment);
  const sourceClass = data.data_source === "replay" ? "source-badge source-replay" : "source-badge";
  const isInsufficient = assessment.level === "INSUFFICIENT_DATA";
  const meterPos = meterPositionPct(assessment.t_ground_c, assessment.threshold_c);

  return (
    <>
      <section className="card" aria-labelledby="tonight-heading">
        <div className="tonight-header-strip">
          <div>
            {profile && (
              <p className="muted-text" style={{ marginBottom: "0.25rem" }}>
                <strong>{profile.first_name}</strong> · {profile.lat_rounded.toFixed(2)}° N,{" "}
                {profile.lon_rounded.toFixed(2)}° E
              </p>
            )}
            <h2
              id="tonight-heading"
              className="section-heading"
              ref={headingRef}
              tabIndex={-1}
              style={{ marginBottom: "0.25rem" }}
            >
              {formatIstDateLabel(data.window_start)}
            </h2>
            <p className="muted-text" style={{ marginBottom: 0 }}>
              Updated {formatIst(data.generated_at)}
            </p>
          </div>

          <span className={sourceClass}>{SOURCE_LABELS[data.data_source]}</span>
        </div>

        <div className="badge-row">
          <RiskBadge level={assessment.level} />
          <span lang="hi" className="chip">
            {LEVEL_HI[assessment.level]}
          </span>
        </div>

        {!isInsufficient && (
          <Meter
            level={assessment.level}
            positionPct={meterPos}
            label={`Frost-o-meter: ${assessment.level}, ground estimate ${formatTemp(
              assessment.t_ground_c
            )} vs threshold ${formatTemp(assessment.threshold_c)}`}
          />
        )}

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

        <div className="badge-row" style={{ marginBottom: 0 }}>
          <ShareWhatsApp data={data} />
          <Link href="/architecture/" className="btn btn-ghost">
            Architecture
          </Link>
        </div>
      </section>

      <section className="card" aria-labelledby="why-heading">
        <h2 id="why-heading" className="section-heading">
          Why this estimate?
        </h2>
        <p className="muted-text">
          Formula: <code>t_ground = t_2m - A × (1 - cloud/100) × max(0, 1 - wind/B) - site</code>{" "}
          (heuristic, unreviewed thresholds; see <Link href="/architecture/">Architecture</Link>).
        </p>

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
    </>
  );
}
