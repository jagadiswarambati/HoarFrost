"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { HeroSlideshow } from "@/components/HeroSlideshow";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Chip } from "@/components/ui/Chip";
import { ErrorState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";
import { Stat } from "@/components/ui/Stat";
import { ApiError, DEMO_HOUSEHOLD_PAYLOAD, createHousehold } from "@/lib/api";
import bgManifest from "@/lib/bgManifest.json";
import { HOME_STRINGS } from "@/lib/i18n";
import { buildPlaceLabel, saveFarm } from "@/lib/savedFarms";

export default function HomePage() {
  const router = useRouter();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState("");
  const [slideshowPaused, setSlideshowPaused] = useState(false);

  async function handleTryDemo() {
    setLoading(true);
    setError(null);
    setStatusMessage("Creating demo household and waking the backend service.");
    try {
      const { household_id } = await createHousehold(DEMO_HOUSEHOLD_PAYLOAD);
      saveFarm({
        id: household_id,
        first_name: DEMO_HOUSEHOLD_PAYLOAD.first_name,
        place_label: buildPlaceLabel(DEMO_HOUSEHOLD_PAYLOAD.lat, DEMO_HOUSEHOLD_PAYLOAD.lon),
      });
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
    <div>
      <section className="hero-band" aria-labelledby="hero-heading">
        <HeroSlideshow slides={bgManifest.slides} paused={slideshowPaused} />

        <div className="hero-inner">
          <p className="hero-honesty-chip">{HOME_STRINGS.honestyChip}</p>

          <h1 id="hero-heading" className="hero-title hero-text-shadow">
            {HOME_STRINGS.heroHeadlineEn}
          </h1>
          <p lang="hi" className="hero-hi hero-text-shadow">
            {HOME_STRINGS.heroHeadlineHi}
          </p>
          <p className="hero-lead hero-text-shadow">{HOME_STRINGS.heroValueEn}</p>

          <div className="hero-actions">
            <Button variant="primary" onClick={handleTryDemo} disabled={loading}>
              {loading ? (
                "Waking up the service…"
              ) : (
                <>
                  <span>{HOME_STRINGS.ctaEn}</span>
                  <span lang="hi" aria-hidden="true">
                    · {HOME_STRINGS.ctaHi}
                  </span>
                </>
              )}
            </Button>
            <Link href="/architecture/" className="btn btn-secondary hero-secondary-link">
              {HOME_STRINGS.secondaryCta}
            </Link>
            <button
              type="button"
              className="btn btn-ghost hero-pause-btn"
              aria-pressed={slideshowPaused}
              onClick={() => setSlideshowPaused((prev) => !prev)}
            >
              {slideshowPaused ? "Play slideshow" : "Pause slideshow"}
            </button>
          </div>

          <div className="sr-only" aria-live="polite" aria-atomic="true">
            {statusMessage}
          </div>

          {loading && (
            <div className="hero-loading-card">
              <p className="muted-text">
                Setting up the demo household. The first request may take a few seconds.
              </p>
              <Skeleton lines={2} label="Creating demo household" />
            </div>
          )}

          {error && (
            <div className="hero-error-wrap">
              <ErrorState
                title="Could not start the demo"
                message={error}
                action={
                  <Button variant="secondary" onClick={handleTryDemo}>
                    Retry
                  </Button>
                }
              />
            </div>
          )}
        </div>
      </section>

      <div className="home-sections">
        <Card aria-labelledby="steps-heading">
          <h2 id="steps-heading" className="section-heading">
            How it works in three steps
          </h2>
          <ol className="steps-grid">
            {HOME_STRINGS.steps.map((step, idx) => (
              <li key={step.title} className="step-item">
                <span className="step-num" aria-hidden="true">
                  {idx + 1}
                </span>
                <div>
                  <h3 className="step-title">{step.title}</h3>
                  <p className="muted-text">{step.body}</p>
                </div>
              </li>
            ))}
          </ol>
        </Card>

        <Card aria-labelledby="preview-heading">
          <div className="badge-row">
            <h2 id="preview-heading" className="section-heading" style={{ margin: 0 }}>
              Tonight preview
            </h2>
            <Chip tone="frost">Sample fixture — not live data</Chip>
          </div>
          <p className="muted-text">
            Example output from the bundled synthetic test fixture (
            <code>replay_sample_cold.json</code>) for a sensitive crop on a low-lying field.
          </p>
          <div className="badge-row">
            <Badge level="HIGH" />
            <Chip>Source: Replay fixture</Chip>
          </div>
          <div className="stat-grid">
            <Stat label="Ground estimate" value="-1.4 °C" />
            <Stat label="Air temp (2 m)" value="2.4 °C" />
            <Stat label="Cloud / Wind" value="0 % · 0.3 m/s" />
          </div>
        </Card>

        <Card aria-labelledby="why-frost-heading">
          <h2 id="why-frost-heading" className="section-heading">
            Why frost is worst on clear, calm nights
          </h2>
          <p className="lead">
            Clouds act like a blanket that traps outgoing heat, and wind mixes warmer air down
            toward the soil. On clear, calm winter nights, radiation cooling lets the ground surface
            drop several degrees below the 2 m forecast air temperature.
          </p>
          <p className="muted-text">
            Source:{" "}
            <a
              href="https://www.fao.org/4/y7223e/y7223e00.htm"
              target="_blank"
              rel="noopener noreferrer"
            >
              FAO Frost Protection Manual
            </a>
          </p>
          <div className="badge-row" style={{ marginBottom: 0 }}>
            <Chip tone="frost">Heuristic</Chip>
            <Chip>Simulated call</Chip>
            <Chip>Replay available</Chip>
          </div>
        </Card>
      </div>
    </div>
  );
}
