"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState, useSyncExternalStore } from "react";
import { HeatStrip } from "@/components/HeatStrip";
import { MonthBarChart, formatMonthLabel } from "@/components/MonthBarChart";
import { TrendChart } from "@/components/TrendChart";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";
import { Toast } from "@/components/ui/Toast";
import {
  ApiError,
  DEMO_HOUSEHOLD_PAYLOAD,
  createHousehold,
  getAnalytics,
  type AnalyticsResponse,
} from "@/lib/api";
import { publishAnalyticsHighCount } from "@/lib/navContext";
import { buildPlaceLabel, saveFarm, useSavedFarms } from "@/lib/savedFarms";

export function AnalyticsClient() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const { farms } = useSavedFarms();
  const householdId = searchParams.get("hh") || farms[0]?.id || "";

  const [monthsParam, setMonthsParam] = useState(12);
  const [data, setData] = useState<AnalyticsResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<{
    message: string;
    requestId?: string;
    status?: number;
  } | null>(null);
  const [retryToken, setRetryToken] = useState(0);

  const online = useSyncExternalStore(
    (cb) => {
      window.addEventListener("online", cb);
      window.addEventListener("offline", cb);
      return () => {
        window.removeEventListener("online", cb);
        window.removeEventListener("offline", cb);
      };
    },
    () => navigator.onLine,
    () => true
  );
  const offline = !online;

  useEffect(() => {
    if (!householdId) return;
    let cancelled = false;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const res = await getAnalytics(householdId, monthsParam);
        if (cancelled) return;
        setData(res);
        const latestMonth = res.months[res.months.length - 1];
        publishAnalyticsHighCount(latestMonth ? latestMonth.nights_high : null);
      } catch (err: unknown) {
        if (cancelled) return;
        if (err instanceof ApiError) {
          setError({ message: err.message, requestId: err.requestId, status: err.status });
        } else {
          setError({
            message: "Could not load analytics right now. Check your connection and try again.",
          });
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, [householdId, monthsParam, retryToken]);

  async function handleStartDemo() {
    try {
      const { household_id } = await createHousehold(DEMO_HOUSEHOLD_PAYLOAD);
      saveFarm({
        id: household_id,
        first_name: DEMO_HOUSEHOLD_PAYLOAD.first_name,
        place_label: buildPlaceLabel(DEMO_HOUSEHOLD_PAYLOAD.lat, DEMO_HOUSEHOLD_PAYLOAD.lon),
      });
      router.push(`/analytics/?hh=${encodeURIComponent(household_id)}`);
    } catch {
      setRetryToken((v) => v + 1);
    }
  }

  const worstMonthName = data?.summary.worst_month
    ? `${formatMonthLabel(data.summary.worst_month)} ${data.summary.worst_month.slice(0, 4)}`
    : null;

  const headline = data
    ? data.summary.high_nights_12m > 0
      ? `${data.summary.high_nights_12m} night${data.summary.high_nights_12m === 1 ? "" : "s"} reached frost risk for ${data.crop} crops in the last ${monthsParam} month${monthsParam === 1 ? "" : "s"}${worstMonthName ? `; ${worstMonthName} was worst.` : "."}`
      : `0 nights reached frost risk for ${data.crop} crops across the loaded ${data.months.length}-month model window.`
    : "";

  return (
    <div>
      {offline && (
        <Toast tone="watch">
          You appear to be offline. Historical analytics cannot refresh until you reconnect.
        </Toast>
      )}

      <div className="tonight-header-strip">
        <div>
          <p className="eyebrow">Analytics</p>
          <h1 className="hero-title" style={{ fontSize: "clamp(1.75rem, 4vw, 2.5rem)" }}>
            Frost history and 12-month trend
          </h1>
        </div>
        {householdId && (
          <Link
            href={`/tonight/?hh=${encodeURIComponent(householdId)}`}
            className="btn btn-secondary"
          >
            Back to tonight
          </Link>
        )}
      </div>

      {householdId && (
        <div className="trends-controls">
          <label htmlFor="analytics-months-select" className="mode-label">
            Range
          </label>
          <select
            id="analytics-months-select"
            className="mode-select"
            value={String(monthsParam)}
            onChange={(e) => setMonthsParam(Number(e.target.value))}
          >
            <option value="3">Last 3 months</option>
            <option value="6">Last 6 months</option>
            <option value="12">Last 12 months</option>
          </select>
        </div>
      )}

      {!householdId && (
        <EmptyState
          title="No household selected"
          message="Start with the demo household to inspect the last 14 nights and the 12-month historical model trend."
          action={
            <Button variant="primary" onClick={handleStartDemo}>
              Try the demo
            </Button>
          }
        />
      )}

      {householdId && loading && (
        <Card>
          <p className="muted-text">Computing historical frost trends…</p>
          <Skeleton lines={5} label="Loading analytics" />
        </Card>
      )}

      {householdId && !loading && error && (
        <ErrorState
          title={error.status === 404 ? "Household not found" : "Could not load analytics"}
          message={error.message}
          requestId={error.requestId}
          action={
            <div className="badge-row">
              <Button variant="primary" onClick={() => setRetryToken((v) => v + 1)}>
                Retry
              </Button>
              {error.status === 404 && (
                <Button variant="secondary" onClick={handleStartDemo}>
                  Try the demo
                </Button>
              )}
            </div>
          }
        />
      )}

      {householdId && !loading && !error && data && (
        <div>
          <p
            className="lead"
            style={{ fontFamily: "var(--font-display)", fontSize: "var(--fs-22)" }}
          >
            {headline}
          </p>
          <p className="muted-text">
            Threshold used: <span className="num">{data.threshold_c.toFixed(1)} °C</span> (
            {data.crop} class).
          </p>

          {data.note && data.note.includes("could not be loaded") && (
            <Toast tone="watch">{data.note}</Toast>
          )}

          {data.nights.length < 3 ? (
            <div className="warning-box" role="note">
              Fewer than 3 recent nights are available ({data.nights.length} loaded). Past model
              weather may be temporarily unreachable.
            </div>
          ) : (
            <div className="section-rule">
              <HeatStrip nights={data.nights} />
              <TrendChart nights={data.nights} />
            </div>
          )}

          <MonthBarChart months={data.months} worstMonth={data.summary.worst_month} />

          {data.months.length > 0 && (
            <section className="section-rule" aria-labelledby="month-table-h">
              <h2 id="month-table-h" className="section-heading">
                Monthly summary table
              </h2>
              <div className="table-wrap">
                <table className="numbers-table">
                  <thead>
                    <tr>
                      <th scope="col">Month</th>
                      <th scope="col">HIGH</th>
                      <th scope="col">WATCH</th>
                      <th scope="col">Coldest night (date)</th>
                      <th scope="col">Mean min</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.months.map((m) => (
                      <tr
                        key={m.month}
                        className={m.month === data.summary.worst_month ? "row-worst" : undefined}
                      >
                        <td>{m.month}</td>
                        <td className="num">{m.nights_high}</td>
                        <td className="num">{m.nights_watch}</td>
                        <td className="num">
                          {m.coldest_c !== null
                            ? `${m.coldest_c.toFixed(1)} °C${m.coldest_date ? ` (${m.coldest_date})` : ""}`
                            : "—"}
                        </td>
                        <td className="num">
                          {m.mean_min_ground_c !== null
                            ? `${m.mean_min_ground_c.toFixed(1)} °C`
                            : "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}

          <section className="section-rule" aria-labelledby="pattern-h">
            <h2 id="pattern-h" className="section-heading">
              Reading the pattern
            </h2>
            <p>
              {data.summary.coldest_c !== null && data.summary.coldest_date
                ? `The coldest estimated ground night in this window was ${data.summary.coldest_c.toFixed(1)} °C on ${data.summary.coldest_date}.`
                : "No single coldest night could be determined from the available data."}
            </p>
            {data.summary.first_frost_date && data.summary.last_frost_date && (
              <p>
                Frost-risk nights in the uncached daily series ran from{" "}
                <span className="num">{data.summary.first_frost_date}</span> to{" "}
                <span className="num">{data.summary.last_frost_date}</span>.
              </p>
            )}
            {(data.summary.longest_high_run ?? 0) > 0 && (
              <p>
                The longest consecutive run of HIGH nights observed was{" "}
                <span className="num">{data.summary.longest_high_run}</span> night
                {data.summary.longest_high_run === 1 ? "" : "s"}.
              </p>
            )}
            {data.summary.this_winter_vs_last_pct !== null && (
              <p>
                Period change:{" "}
                <span className="num">
                  {data.summary.this_winter_vs_last_pct > 0 ? "+" : ""}
                  {data.summary.this_winter_vs_last_pct.toFixed(1)}%
                </span>
                .
              </p>
            )}
          </section>

          <footer className="section-rule">
            <p className="muted-text" style={{ marginBottom: 0 }}>
              {data.note} Source:{" "}
              <a
                href="https://open-meteo.com/en/docs/historical-weather-api"
                target="_blank"
                rel="noopener noreferrer"
              >
                Open-Meteo Historical Weather API
              </a>
              .
            </p>
          </footer>
        </div>
      )}
    </div>
  );
}
