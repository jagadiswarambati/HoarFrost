"use client";

import { useEffect, useState } from "react";

export interface SlideAsset {
  id: string;
  src1280: string;
  src640: string;
  width: number;
  height: number;
}

interface NetworkInformationLike {
  saveData?: boolean;
  effectiveType?: string;
}

interface NavigatorWithConnection extends Navigator {
  connection?: NetworkInformationLike;
}

export const SLIDE_DURATION_MS = 6000;

export function shouldUseStaticSlide(): boolean {
  if (typeof window === "undefined") {
    return false;
  }
  const prefersReduced =
    typeof window.matchMedia === "function" &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (prefersReduced) {
    return true;
  }
  const conn = (navigator as NavigatorWithConnection).connection;
  if (conn?.saveData === true) {
    return true;
  }
  if (conn?.effectiveType === "2g" || conn?.effectiveType === "slow-2g") {
    return true;
  }
  return false;
}

/**
 * Finite single-pass hero slideshow (PROMPT_POLISH D2 + ADR-0008):
 * cross-fades once through the photos (~6 s each), stops permanently on the final photo
 * (never loops), pauses while hovered or focused, and shows only slide 1 on reduced motion / Save-Data.
 */
export function HeroSlideshow({
  slides,
  paused = false,
}: {
  slides: readonly SlideAsset[];
  paused?: boolean;
}) {
  const [staticOnly, setStaticOnly] = useState(false);
  const [loadedExtra, setLoadedExtra] = useState(false);
  const [failedIds, setFailedIds] = useState<Record<string, boolean>>({});
  const [activeIndex, setActiveIndex] = useState(0);

  useEffect(() => {
    const forceStatic = shouldUseStaticSlide();
    if (forceStatic) {
      const id = window.setTimeout(() => setStaticOnly(true), 0);
      return () => window.clearTimeout(id);
    }

    let cancelled = false;
    const enableExtra = () => {
      if (!cancelled) {
        setLoadedExtra(true);
      }
    };

    const scheduleIdle = () => {
      const win = window as Window & {
        requestIdleCallback?: (cb: () => void, opts?: { timeout: number }) => number;
      };
      if (typeof win.requestIdleCallback === "function") {
        win.requestIdleCallback(enableExtra, { timeout: 1500 });
      } else {
        window.setTimeout(enableExtra, 400);
      }
    };

    if (document.readyState === "complete") {
      scheduleIdle();
    } else {
      window.addEventListener("load", scheduleIdle, { once: true });
      return () => {
        cancelled = true;
        window.removeEventListener("load", scheduleIdle);
      };
    }

    return () => {
      cancelled = true;
    };
  }, []);

  const candidates = staticOnly || !loadedExtra ? slides.slice(0, 1) : slides;
  const visibleSlides = candidates.filter((slide) => !failedIds[slide.id]);
  const lastIndex = Math.max(0, visibleSlides.length - 1);
  const clampedIndex = Math.min(activeIndex, lastIndex);
  const finished = !staticOnly && loadedExtra && clampedIndex >= lastIndex;

  useEffect(() => {
    if (staticOnly || paused || visibleSlides.length <= 1 || clampedIndex >= lastIndex) {
      return;
    }
    const timer = window.setTimeout(() => {
      setActiveIndex((prev) => Math.min(prev + 1, lastIndex));
    }, SLIDE_DURATION_MS);
    return () => window.clearTimeout(timer);
  }, [staticOnly, paused, visibleSlides.length, clampedIndex, lastIndex]);

  return (
    <div className="hero-media" aria-hidden="true" data-finished={finished ? "true" : "false"}>
      {visibleSlides.map((slide, idx) => {
        const isActive = idx === clampedIndex;
        return (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            key={slide.id}
            src={slide.src1280}
            srcSet={`${slide.src640} 640w, ${slide.src1280} 1280w`}
            sizes="100vw"
            width={slide.width}
            height={slide.height}
            alt=""
            fetchPriority={idx === 0 ? "high" : "low"}
            decoding={idx === 0 ? "sync" : "async"}
            className={
              isActive
                ? staticOnly || paused || finished
                  ? "hero-slide hero-slide-active hero-slide-paused"
                  : "hero-slide hero-slide-active"
                : "hero-slide"
            }
            onError={() => setFailedIds((prev) => ({ ...prev, [slide.id]: true }))}
          />
        );
      })}
      <div className="hero-scrim" />
    </div>
  );
}
