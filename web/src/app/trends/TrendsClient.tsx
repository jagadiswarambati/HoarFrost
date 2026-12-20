"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState, useSyncExternalStore } from "react";
import { HeatStrip, formatShortNightDate } from "@/components/HeatStrip";
import { TrendChart } from "@/components/TrendChart";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";
import { Stat } from "@/components/ui/Stat";
import { Toast } from "@/components/ui/Toast";
import {
  ApiError,
  DEMO_HOUSEHOLD_PAYLOAD,
  createHousehold,
  getHistory,
  type HistoryResponse,
} from "@/lib/api";
import { TRENDS_STRINGS } from "@/lib/i18n";

export function TrendsClient() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const householdId = searchParams.get("hh");
  const initialDaysParam = Number(searchParams.get("days") ?? "14");
  const initialDays = [7, 14, 30].includes(initialDaysParam) ? initialDaysParam : 14;

  const [days, setDays] = useState<number>(initialDays);
  const [history, setHistory] = useState<HistoryResponse | null>(null);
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
        const res = await getHistory(householdId!, days);
        if (!cancelled) setHistory(res);
      } catch (err: unknown) {
        if (cancelled) return;
        if (err instanceof ApiError) {
          setError({ message: err.message, requestId: err.requestId, status: err.status });
        } else {
          setError({
            message: "Could not load past trends right now. Check your connection and try again.",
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
  }, [householdId, days, retryToken]);

  async function handleStartDemo() {
    try {
      const { household_id } = await createHousehold(DEMO_HOUSEHOLD_PAYLOAD);
      router.push(`/trends/?hh=${encodeURIComponent(household_id)}`);
    } catch {
      setRetryToken((v) => v + 1);
    }
  }

  const nights = history?.nights ?? [];
  const highCount = nights.filter((n) => n.level === "HIGH").length;
  const coldestDateLabel = history?.summary.coldest_night
    ? formatShortNightDate(history.summary.coldest_night).replace(/^[A-Za-z]+\s+/, "")
    : null;
  const coldestTempLabel =
    history?.summary.coldest_temp_c !== null && history?.summary.coldest_temp_c !== undefined
      ? `${history.summary.coldest_temp_c.toFixed(1)} °C`
      : null;

  const summaryEn =
    coldestTempLabel && coldestDateLabel
      ? TRENDS_STRINGS.summaryEn(highCount, nights.length, coldestTempLabel, coldestDateLabel)
      : TRENDS_STRINGS.summaryEnNoCold(highCount, nights.length);
  const summaryHi =
    coldestTempLabel && coldestDateLabel
      ? TRENDS_STRINGS.summaryHi(highCount, nights.length, coldestTempLabel, coldestDateLabel)
      : TRENDS_STRINGS.summaryHiNoCold(highCount, nights.length);

  const totalActionsDone = nights.reduce((acc, n) => acc + n.actions_done, 0);
  const totalActions = nights.reduce((acc, n) => acc + n.actions_total, 0);
  const actionsTileValue =
    history?.summary.adherence_pct !== null && history?.summary.adherence_pct !== undefined
      ? `${history.summary.adherence_pct.toFixed(0)}% (${totalActionsDone}/${totalActions})`
      : "No actions";

  return (
    <div>
      {offline && (
        <Toast tone="watch">
          You appear to be offline. Past trends may be unavailable until your connection returns.
        </Toast>
      )}

      <div className="tonight-header-strip">
        <div>
          <h1 className="hero-title" style={{ fontSize: "clamp(1.75rem, 4vw, 2.5rem)" }}>
            Past cold-night trends
          </h1>
          <p className="muted-text" style={{ marginBottom: 0 }}>
            {TRENDS_STRINGS.honestyNotice}
          </p>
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
        <section className="trends-controls" aria-label="Trend window">
          <label htmlFor="trends-days-select" className="mode-label">
            Window
          </label>
          <select
            id="trends-days-select"
            className="mode-select"
            value={String(days)}
            onChange={(e) => setDays(Number(e.target.value))}
          >
            <option value="7">Last 7 nights</option>
            <option value="14">Last 14 nights</option>
            <option value="30">Last 30 nights</option>
          </select>
        </section>
      )}

      {!householdId && (
        <EmptyState
          title="No household selected"
          message="Start from the home page or click Try the demo to inspect recent cold-night model trends."
          action={
            <div className="badge-row">
              <Button variant="primary" onClick={handleStartDemo}>
                Try the demo
              </Button>
              <Link href="/" className="btn btn-secondary">
                Back to home
              </Link>
            </div>
          }
        />
      )}

      {householdId && loading && (
        <Card>
          <p className="muted-text">Loading past nights…</p>
          <Skeleton lines={5} label="Loading past trends" />
        </Card>
      )}

      {householdId && !loading && error && (
        <ErrorState
          title={error.status === 404 ? "Household not found" : "Could not load past trends"}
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

      {householdId && !loading && !error && history && (
        <div className="stack">
          <Card aria-label="Summary">
            <p className="section-heading" style={{ marginBottom: "var(--sp-8)" }}>
              {summaryEn}
            </p>
            <p lang="hi" className="muted-text" style={{ marginTop: 0 }}>
              {summaryHi}
            </p>
            <div className="stats-grid" style={{ marginTop: "var(--sp-16)" }}>
              <Stat
                label="Nights at risk (HIGH/WATCH)"
                value={`${history.summary.nights_at_risk} of ${nights.length}`}
              />
              <Stat
                label="Coldest night"
                value={
                  coldestTempLabel && coldestDateLabel
                    ? `${coldestTempLabel} (${coldestDateLabel})`
                    : "—"
                }
              />
              <Stat label="Actions done" value={actionsTileValue} />
            </div>
          </Card>

          {history.note && history.note !== TRENDS_STRINGS.honestyNotice && (
            <Toast tone="watch">{history.note}</Toast>
          )}

          {nights.length < 3 ? (
            <Card aria-label="Limited history">
              <h2 className="section-heading">Fewer than 3 nights available yet</h2>
              <p className="muted-text" style={{ marginBottom: 0 }}>
                Only {nights.length} {nights.length === 1 ? "night is" : "nights are"} available for
                this household right now. Check back after more forecasts are stored or when past
                model weather is reachable.
              </p>
            </Card>
          ) : null}

          {nights.length > 0 && (
            <>
              <HeatStrip nights={nights} />
              <TrendChart nights={nights} />
            </>
          )}
        </div>
      )}
    </div>
  );
}
