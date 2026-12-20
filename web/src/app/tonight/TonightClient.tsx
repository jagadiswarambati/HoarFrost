"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { CallPlayer } from "@/components/CallPlayer";
import { ModuleCard } from "@/components/ModuleCard";
import { ProfileCard } from "@/components/ProfileCard";
import { ReplayBanner } from "@/components/ReplayBanner";
import { TonightPanel } from "@/components/TonightPanel";
import {
  ApiError,
  getHousehold,
  getTonight,
  listScenarios,
  type HouseholdProfile,
  type ScenarioInfo,
  type TonightResponse,
} from "@/lib/api";

export function TonightClient() {
  const searchParams = useSearchParams();
  const householdId = searchParams.get("hh")?.trim() ?? "";
  const initialScenario = searchParams.get("scenario")?.trim() || null;
  const initialKind = searchParams.get("kind")?.trim() === "8pm" ? "8pm" : "4pm";

  const [selectedScenario, setSelectedScenario] = useState<string | null>(initialScenario);
  const [selectedKind, setSelectedKind] = useState<"4pm" | "8pm">(initialKind);
  const [scenarios, setScenarios] = useState<ScenarioInfo[]>([]);
  const [profile, setProfile] = useState<HouseholdProfile | null>(null);
  const [tonight, setTonight] = useState<TonightResponse | null>(null);
  const [reloadCount, setReloadCount] = useState(0);
  const [loadedKey, setLoadedKey] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState("");
  const headingRef = useRef<HTMLHeadingElement | null>(null);

  const requestKey = `${householdId}:${selectedScenario ?? "live"}:${selectedKind}:${reloadCount}`;
  const loading = Boolean(householdId) && loadedKey !== requestKey;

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
        const message =
          err instanceof ApiError
            ? err.message
            : "Could not load tonight's forecast. Check your connection and try again.";
        setError(message);
        setLoadedKey(key);
        setStatusMessage(message);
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

  const displayError = householdId
    ? error
    : "No household id was provided. Start from the home page to try the demo.";

  const replayActive = tonight?.data_source === "replay" && Boolean(tonight.scenario);

  return (
    <div>
      {replayActive && tonight?.scenario && <ReplayBanner scenario={tonight.scenario} />}

      <h1 className="hero-title">Tonight&apos;s cold-night plan</h1>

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
        </section>
      )}

      <div className="sr-only" aria-live="polite" aria-atomic="true">
        {statusMessage}
      </div>

      {loading && (
        <section className="card" aria-busy="true">
          <p>Loading tonight&apos;s weather assessment…</p>
          <div className="skeleton" aria-hidden="true" />
          <div className="skeleton" aria-hidden="true" />
          <div className="skeleton skeleton-short" aria-hidden="true" />
        </section>
      )}

      {!loading && displayError && (
        <section className="error-box" role="alert">
          <p>{displayError}</p>
          <div className="badge-row">
            {householdId && (
              <>
                <button type="button" className="btn btn-secondary" onClick={handleRetry}>
                  Retry
                </button>
                {selectedScenario && (
                  <button
                    type="button"
                    className="btn btn-secondary"
                    onClick={() => handleModeChange("")}
                  >
                    Back to live mode
                  </button>
                )}
              </>
            )}
            <Link href="/" className="btn btn-primary">
              Back to home
            </Link>
          </div>
        </section>
      )}

      {!loading && !displayError && profile && tonight && (
        <>
          <ProfileCard profile={profile} />
          <TonightPanel data={tonight} headingRef={headingRef} />
          {tonight.modules && tonight.modules.length > 0 ? (
            tonight.modules.map((mod) => <ModuleCard key={mod.name} module={mod} />)
          ) : !tonight.assessment.cold_risk && tonight.assessment.level !== "INSUFFICIENT_DATA" ? (
            <section className="card" aria-label="Cold-night modules">
              <p className="lead">
                No cold risk tonight — no frost, livestock, or heater actions are needed.
              </p>
            </section>
          ) : null}
          <CallPlayer
            key={`${selectedScenario ?? "live"}:${selectedKind}`}
            householdId={profile.household_id}
            scenario={selectedScenario}
            kind={selectedKind}
          />
        </>
      )}
    </div>
  );
}
