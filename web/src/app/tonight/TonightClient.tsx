"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { CallPlayer } from "@/components/CallPlayer";
import { CropSuggestionsCard } from "@/components/CropSuggestionsCard";
import { ModuleCard } from "@/components/ModuleCard";
import { NightChart } from "@/components/NightChart";
import { ProfileCard } from "@/components/ProfileCard";
import { ReplayBanner } from "@/components/ReplayBanner";
import { TonightPanel } from "@/components/TonightPanel";
import { WhatIfSlider } from "@/components/WhatIfSlider";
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
  getCropSuggestions,
  getHousehold,
  getTonight,
  listScenarios,
  type CropSuggestionsResponse,
  type HouseholdProfile,
  type ScenarioInfo,
  type TonightResponse,
} from "@/lib/api";
import { publishTonightLevel } from "@/lib/navContext";
import { buildPlaceLabel, saveFarm } from "@/lib/savedFarms";

export function TonightClient() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const householdId = searchParams.get("hh")?.trim() ?? "";
  const initialScenario = searchParams.get("scenario")?.trim() || null;
  const initialKind = searchParams.get("kind")?.trim() === "8pm" ? "8pm" : "4pm";

  const [selectedScenario, setSelectedScenario] = useState<string | null>(initialScenario);
  const [selectedKind, setSelectedKind] = useState<"4pm" | "8pm">(initialKind);
  const [scenarios, setScenarios] = useState<ScenarioInfo[]>([]);
  const [profile, setProfile] = useState<HouseholdProfile | null>(null);
  const [tonight, setTonight] = useState<TonightResponse | null>(null);
  const [suggestions, setSuggestions] = useState<CropSuggestionsResponse | null>(null);
  const [reloadCount, setReloadCount] = useState(0);
  const [loadedKey, setLoadedKey] = useState<string | null>(null);
  const [error, setError] = useState<{ status: number; message: string; requestId: string } | null>(
    null
  );
  const [offline, setOffline] = useState(false);
  const [statusMessage, setStatusMessage] = useState("");
  const headingRef = useRef<HTMLHeadingElement | null>(null);

  const requestKey = `${householdId}:${selectedScenario ?? "live"}:${selectedKind}:${reloadCount}`;
  const loading = Boolean(householdId) && loadedKey !== requestKey;

  useEffect(() => {
    const syncOnline = () => setOffline(!navigator.onLine);
    syncOnline();
    window.addEventListener("online", syncOnline);
    window.addEventListener("offline", syncOnline);
    return () => {
      window.removeEventListener("online", syncOnline);
      window.removeEventListener("offline", syncOnline);
    };
  }, []);

  useEffect(() => {
    let active = true;
    listScenarios()
      .then((res) => {
        if (!active) return;
        setScenarios(res.scenarios);
      })
      .catch(() => {
        // Keep Live mode working if scenario listing fails.
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!householdId) return;
    let active = true;
    getCropSuggestions(householdId)
      .then((res) => {
        if (active) setSuggestions(res);
      })
      .catch(() => {
        // Optional card: keep /tonight/ working if suggestions fail.
      });
    return () => {
      active = false;
    };
  }, [householdId]);

  useEffect(() => {
    if (!householdId) {
      return;
    }
    let active = true;
    const key = `${householdId}:${selectedScenario ?? "live"}:${selectedKind}:${reloadCount}`;

    Promise.all([
      getHousehold(householdId),
      getTonight(householdId, selectedScenario, selectedKind),
    ])
      .then(([hh, tonightData]) => {
        if (!active) return;
        setProfile(hh);
        setTonight(tonightData);
        publishTonightLevel(tonightData.assessment.level);
        saveFarm({
          id: hh.household_id,
          first_name: hh.first_name,
          place_label: buildPlaceLabel(hh.lat_rounded, hh.lon_rounded),
        });
        setError(null);
        setLoadedKey(key);
        setStatusMessage(
          tonightData.data_source === "replay" && tonightData.scenario
            ? `Loaded replay night: ${tonightData.scenario.place}, ${tonightData.scenario.night_date}.`
            : "Loaded tonight's frost risk assessment."
        );
        window.setTimeout(() => {
          headingRef.current?.focus();
        }, 0);
      })
      .catch((err: unknown) => {
        if (!active) return;
        if (err instanceof ApiError) {
          setError({ status: err.status, message: err.message, requestId: err.requestId });
          setStatusMessage(err.message);
        } else {
          const message = "Could not load tonight's forecast. Check your connection and try again.";
          setError({ status: 0, message, requestId: "none" });
          setStatusMessage(message);
        }
        setLoadedKey(key);
      });

    return () => {
      active = false;
    };
  }, [householdId, selectedScenario, selectedKind, reloadCount]);

  useEffect(() => {
    if (tonight?.data_source === "replay" && tonight.scenario) {
      document.title = `Replay: ${tonight.scenario.place}, ${tonight.scenario.night_date} — Hoarfrost`;
    } else {
      document.title = "Tonight's cold-night plan — Hoarfrost";
    }
  }, [tonight]);

  function handleModeChange(value: string) {
    const nextScenario = value === "" ? null : value;
    setSelectedScenario(nextScenario);
    setError(null);
    setStatusMessage(
      nextScenario ? `Switching to replay scenario ${nextScenario}.` : "Switching to live mode."
    );
    if (typeof window !== "undefined" && householdId) {
      const url = new URL(window.location.href);
      url.searchParams.set("hh", householdId);
      if (nextScenario) {
        url.searchParams.set("scenario", nextScenario);
      } else {
        url.searchParams.delete("scenario");
      }
      window.history.replaceState({}, "", url.toString());
    }
  }

  function handleRetry() {
    setError(null);
    setStatusMessage("Retrying forecast load.");
    setReloadCount((c) => c + 1);
  }

  async function handleStartDemo() {
    try {
      const { household_id } = await createHousehold(DEMO_HOUSEHOLD_PAYLOAD);
      router.push(`/tonight/?hh=${encodeURIComponent(household_id)}`);
    } catch {
      handleRetry();
    }
  }

  const replayActive = tonight?.data_source === "replay" && Boolean(tonight.scenario);
  const canWhatIf =
    tonight &&
    tonight.assessment.level !== "INSUFFICIENT_DATA" &&
    tonight.assessment.t_2m_c !== null &&
    tonight.assessment.cloud_pct !== null &&
    tonight.assessment.wind_ms !== null &&
    tonight.assessment.threshold_c !== null;

  return (
    <div>
      {replayActive && tonight?.scenario && <ReplayBanner scenario={tonight.scenario} />}

      {(offline || tonight?.offline_stale) && (
        <Toast tone="watch">
          <span>
            Last updated{" "}
            {(() => {
              const iso = tonight?.cached_at ?? tonight?.generated_at;
              if (!iso) return "earlier";
              const dt = new Date(iso);
              if (Number.isNaN(dt.getTime())) return "earlier";
              return new Intl.DateTimeFormat("en-GB", {
                timeZone: "Asia/Kolkata",
                hour: "2-digit",
                minute: "2-digit",
                hour12: false,
              }).format(dt);
            })()}{" "}
            IST, you are offline.
          </span>{" "}
          <span lang="hi">
            अंतिम अपडेट{" "}
            {(() => {
              const iso = tonight?.cached_at ?? tonight?.generated_at;
              if (!iso) return "पहले";
              const dt = new Date(iso);
              if (Number.isNaN(dt.getTime())) return "पहले";
              return new Intl.DateTimeFormat("en-GB", {
                timeZone: "Asia/Kolkata",
                hour: "2-digit",
                minute: "2-digit",
                hour12: false,
              }).format(dt);
            })()}{" "}
            IST, आप ऑफ़लाइन हैं।
          </span>
        </Toast>
      )}

      <h1 className="hero-title" style={{ fontSize: "clamp(1.75rem, 4vw, 2.5rem)" }}>
        Tonight&apos;s cold-night plan
      </h1>

      {householdId && (
        <section className="mode-selector" aria-label="Weather data mode">
          <label htmlFor="data-mode-select" className="mode-label">
            Data mode
          </label>
          <select
            id="data-mode-select"
            className="mode-select"
            value={selectedScenario ?? ""}
            onChange={(e) => handleModeChange(e.target.value)}
          >
            <option value="">Live now (forecast / cache)</option>
            {scenarios.map((s) => (
              <option key={s.id} value={s.id}>
                Replay: {s.place} ({s.night_date}) — {s.label}
              </option>
            ))}
            {selectedScenario && !scenarios.some((s) => s.id === selectedScenario) && (
              <option value={selectedScenario}>Replay: {selectedScenario}</option>
            )}
          </select>
          <label htmlFor="call-kind-select" className="mode-label">
            Call time
          </label>
          <select
            id="call-kind-select"
            className="mode-select"
            value={selectedKind}
            onChange={(e) => setSelectedKind(e.target.value === "8pm" ? "8pm" : "4pm")}
          >
            <option value="4pm">4 PM (crop &amp; livestock)</option>
            <option value="8pm">8 PM (includes heater safety)</option>
          </select>
          <Link
            href={`/analytics/?hh=${encodeURIComponent(householdId)}`}
            className="btn btn-secondary"
          >
            Analytics (14d / 12m)
          </Link>
          <Link
            href={`/advisor/?hh=${encodeURIComponent(householdId)}`}
            className="btn btn-secondary"
          >
            Ask advisor
          </Link>
        </section>
      )}

      <div className="sr-only" aria-live="polite" aria-atomic="true">
        {statusMessage}
      </div>

      {!householdId && (
        <EmptyState
          title="No household selected"
          message="Start from the home page or click Try the demo to create a temporary household profile."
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

      {loading && (
        <Card>
          <p className="muted-text">Loading tonight&apos;s weather assessment…</p>
          <Skeleton lines={4} label="Loading tonight's assessment" />
        </Card>
      )}

      {!loading && householdId && error?.status === 404 && (
        <EmptyState
          title="Household not found or expired"
          message="Demo households expire automatically after 14 days. Create a fresh demo profile to check tonight's forecast."
          action={
            <div className="badge-row">
              <Button variant="primary" onClick={handleStartDemo}>
                Try the demo
              </Button>
              {selectedScenario && (
                <Button variant="secondary" onClick={() => handleModeChange("")}>
                  Back to live mode
                </Button>
              )}
              <Link href="/" className="btn btn-secondary">
                Back to home
              </Link>
            </div>
          }
        />
      )}

      {!loading && householdId && error && error.status !== 404 && (
        <ErrorState
          title="Could not load tonight's forecast"
          message={error.message}
          requestId={error.requestId !== "none" ? error.requestId : undefined}
          action={
            <div className="badge-row">
              <Button variant="secondary" onClick={handleRetry}>
                Retry
              </Button>
              {selectedScenario && (
                <Button variant="secondary" onClick={() => handleModeChange("")}>
                  Back to live mode
                </Button>
              )}
              <Link href="/" className="btn btn-primary">
                Back to home
              </Link>
            </div>
          }
        />
      )}

      {!loading && !error && profile && tonight && (
        <>
          <TonightPanel data={tonight} profile={profile} headingRef={headingRef} />

          {tonight.inputs && tonight.inputs.length > 0 && (
            <NightChart
              inputs={tonight.inputs}
              thresholdC={tonight.assessment.threshold_c}
              fieldPosition={profile.field_position}
            />
          )}

          {canWhatIf && (
            <WhatIfSlider
              key={`${tonight.anchor_date}:${tonight.data_source}:${selectedScenario ?? "live"}`}
              baseTemp2mC={tonight.assessment.t_2m_c!}
              initialCloudPct={tonight.assessment.cloud_pct!}
              initialWindMs={tonight.assessment.wind_ms!}
              thresholdC={tonight.assessment.threshold_c!}
              fieldPosition={profile.field_position}
            />
          )}

          {tonight.modules && tonight.modules.length > 0 ? (
            tonight.modules.map((mod) => <ModuleCard key={mod.name} module={mod} />)
          ) : !tonight.assessment.cold_risk && tonight.assessment.level !== "INSUFFICIENT_DATA" ? (
            <Card aria-label="Cold-night modules">
              <p className="lead" style={{ marginBottom: 0 }}>
                No cold risk tonight — no frost, livestock, or heater actions are needed.
              </p>
            </Card>
          ) : null}

          <CallPlayer
            key={`${selectedScenario ?? "live"}:${selectedKind}`}
            householdId={profile.household_id}
            scenario={selectedScenario}
            kind={selectedKind}
          />

          <CropSuggestionsCard data={suggestions} />

          <ProfileCard profile={profile} />
        </>
      )}
    </div>
  );
}
