"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { CallPlayer } from "@/components/CallPlayer";
import { ProfileCard } from "@/components/ProfileCard";
import { TonightPanel } from "@/components/TonightPanel";
import {
  ApiError,
  getHousehold,
  getTonight,
  type HouseholdProfile,
  type TonightResponse,
} from "@/lib/api";

export function TonightClient() {
  const searchParams = useSearchParams();
  const householdId = searchParams.get("hh")?.trim() ?? "";
  const [profile, setProfile] = useState<HouseholdProfile | null>(null);
  const [tonight, setTonight] = useState<TonightResponse | null>(null);
  const [reloadCount, setReloadCount] = useState(0);
  const [loadedKey, setLoadedKey] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState("");
  const headingRef = useRef<HTMLHeadingElement | null>(null);
  const requestKey = `${householdId}:${reloadCount}`;
  const loading = Boolean(householdId) && loadedKey !== requestKey;

  useEffect(() => {
    if (!householdId) {
      return;
    }
    let active = true;
    const key = `${householdId}:${reloadCount}`;

    Promise.all([getHousehold(householdId), getTonight(householdId)])
      .then(([hh, tonightData]) => {
        if (!active) return;
        setProfile(hh);
        setTonight(tonightData);
        setError(null);
        setLoadedKey(key);
        setStatusMessage("Loaded tonight's frost risk assessment.");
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
  }, [householdId, reloadCount]);

  function handleRetry() {
    setError(null);
    setStatusMessage("Retrying forecast load.");
    setReloadCount((c) => c + 1);
  }

  const displayError = householdId
    ? error
    : "No household id was provided. Start from the home page to try the demo.";

  return (
    <div>
      <h1 className="hero-title">Tonight&apos;s cold-night plan</h1>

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
              <button type="button" className="btn btn-secondary" onClick={handleRetry}>
                Retry
              </button>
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
          <CallPlayer householdId={profile.household_id} />
        </>
      )}
    </div>
  );
}
