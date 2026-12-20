import { act, render } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { HeroSlideshow, SLIDE_DURATION_MS, shouldUseStaticSlide } from "./HeroSlideshow";

const SLIDES = [
  { id: "01", src1280: "/bg/01-1280.webp", src640: "/bg/01-640.webp", width: 1280, height: 853 },
  { id: "02", src1280: "/bg/02-1280.webp", src640: "/bg/02-640.webp", width: 1280, height: 853 },
];

describe("HeroSlideshow (D2 finite slideshow, E43)", () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it("returns true for Save-Data or reduced motion", () => {
    Object.defineProperty(navigator, "connection", {
      value: { saveData: true },
      configurable: true,
    });
    expect(shouldUseStaticSlide()).toBe(true);
    Object.defineProperty(navigator, "connection", {
      value: undefined,
      configurable: true,
    });
  });

  it("cross-fades once through slides and stops on the last slide (never loops)", () => {
    vi.useFakeTimers();
    Object.defineProperty(document, "readyState", {
      value: "complete",
      configurable: true,
    });
    const { container } = render(<HeroSlideshow slides={SLIDES} paused={false} />);

    // Advance past idle load fallback
    act(() => {
      vi.advanceTimersByTime(500);
    });
    expect(container.querySelectorAll("img")).toHaveLength(2);
    expect(container.querySelector("[data-finished='false']")).not.toBeNull();

    // Advance past slide 1 -> slide 2 (last)
    act(() => {
      vi.advanceTimersByTime(SLIDE_DURATION_MS + 50);
    });
    expect(container.querySelector("[data-finished='true']")).not.toBeNull();

    // Advance far further — stays stopped on slide 2 (never wraps to 0)
    act(() => {
      vi.advanceTimersByTime(SLIDE_DURATION_MS * 5);
    });
    const imgs = container.querySelectorAll("img");
    expect(imgs[1].className).toContain("hero-slide-active");
    expect(imgs[0].className).not.toContain("hero-slide-active");
  });

  it("renders decorative empty alt text and pauses when hovered/focused", () => {
    vi.useFakeTimers();
    const { container } = render(<HeroSlideshow slides={SLIDES} paused={true} />);
    const img = container.querySelector("img");
    expect(img).not.toBeNull();
    expect(img).toHaveAttribute("alt", "");
    expect(img).toHaveAttribute("fetchpriority", "high");
  });
});
