"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { HeroSlideshow } from "@/components/HeroSlideshow";
import { SampleReadingBand } from "@/components/SampleReadingBand";
import { Button } from "@/components/ui/Button";
import { ErrorState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";
import { ApiError, DEMO_HOUSEHOLD_PAYLOAD, createHousehold } from "@/lib/api";
import bgManifest from "@/lib/bgManifest.json";
import { HOME_STRINGS } from "@/lib/i18n";
import { buildPlaceLabel, saveFarm } from "@/lib/savedFarms";

export default function HomePage() {
  const router = useRouter();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState("");
  const [heroPaused, setHeroPaused] = useState(false);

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
      <section
        className="hero-band"
        aria-labelledby="hero-heading"
        onMouseEnter={() => setHeroPaused(true)}
        onMouseLeave={() => setHeroPaused(false)}
        onFocusCapture={() => setHeroPaused(true)}
        onBlurCapture={() => setHeroPaused(false)}
      >
        <HeroSlideshow slides={bgManifest.slides} paused={heroPaused} />

        <div className="hero-inner">
          <h1 id="hero-heading" className="hero-title hero-text-shadow">
            {HOME_STRINGS.heroHeadlineEn}
          </h1>
          <p lang="hi" className="hero-hi hero-text-shadow">
            {HOME_STRINGS.heroHeadlineHi}
          </p>
          <p className="hero-lead hero-text-shadow">{HOME_STRINGS.heroValueEn}</p>
          <p className="hero-heuristic-note">{HOME_STRINGS.heuristicNote}</p>

          <div className="hero-actions">
            <Button variant="primary" onClick={handleTryDemo} disabled={loading}>
              {loading ? "Waking up the service…" : HOME_STRINGS.ctaEn}
            </Button>
            <Link href="/login/" className="hero-text-link">
              {HOME_STRINGS.loginLinkEn}
            </Link>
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

      <SampleReadingBand />
    </div>
  );
}
