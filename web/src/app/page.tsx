"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { ApiError, DEMO_HOUSEHOLD_PAYLOAD, createHousehold } from "@/lib/api";

export default function HomePage() {
  const router = useRouter();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState("");

  async function handleTryDemo() {
    setLoading(true);
    setError(null);
    setStatusMessage("Creating demo household and waking the backend service.");
    try {
      const { household_id } = await createHousehold(DEMO_HOUSEHOLD_PAYLOAD);
      router.push(`/tonight/?hh=${encodeURIComponent(household_id)}`);
    } catch (err) {
      const message =
        err instanceof ApiError
          ? err.message
          : "The Hoarfrost API could not be reached. Please try again.";
      setError(message);
      setStatusMessage(message);
      setLoading(false);
    }
  }

  return (
    <section className="card" aria-labelledby="hero-heading">
      <h1 id="hero-heading" className="hero-title">
        Tonight&apos;s cold, handled before dusk.
      </h1>
      <p className="lead">
        Hoarfrost is designed for farming households in India to check tonight&apos;s ground-frost
        risk using clear weather numbers and get simple evening guidance before dark. Try a
        one-click demo profile for Ramesh (sensitive crop, calf, charcoal heater) with no login
        required.
      </p>

      <p className="notice">
        Heuristic estimate, not a validated agronomic model; the call is simulated in this app.
      </p>

      <button type="button" className="btn btn-primary" onClick={handleTryDemo} disabled={loading}>
        {loading ? "Waking up the service…" : "Try the demo"}
      </button>

      <div className="sr-only" aria-live="polite" aria-atomic="true">
        {statusMessage}
      </div>

      {loading && (
        <div style={{ marginTop: "1rem" }} aria-busy="true">
          <p>Setting up the demo household. The first request may take a few seconds.</p>
          <div className="skeleton" aria-hidden="true" />
          <div className="skeleton skeleton-short" aria-hidden="true" />
        </div>
      )}

      {error && (
        <div className="error-box" role="alert">
          <p>{error}</p>
          <button type="button" className="btn btn-secondary" onClick={handleTryDemo}>
            Retry
          </button>
        </div>
      )}
    </section>
  );
}
