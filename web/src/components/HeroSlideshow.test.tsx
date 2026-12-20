import { fireEvent, render, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { HeroSlideshow, shouldUseStaticSlide, type SlideAsset } from "./HeroSlideshow";

const SLIDES: SlideAsset[] = [
  { id: "01", src1280: "/bg/01-1280.webp", src640: "/bg/01-640.webp", width: 1280, height: 720 },
  { id: "02", src1280: "/bg/02-1280.webp", src640: "/bg/02-640.webp", width: 1280, height: 720 },
];

afterEach(() => {
  vi.restoreAllMocks();
});

describe("HeroSlideshow (F1)", () => {
  it("detects Save-Data and slow connections via shouldUseStaticSlide", () => {
    Object.defineProperty(navigator, "connection", {
      configurable: true,
      value: { saveData: true, effectiveType: "4g" },
    });
    expect(shouldUseStaticSlide()).toBe(true);

    Object.defineProperty(navigator, "connection", {
      configurable: true,
      value: { saveData: false, effectiveType: "2g" },
    });
    expect(shouldUseStaticSlide()).toBe(true);

    Object.defineProperty(navigator, "connection", {
      configurable: true,
      value: { saveData: false, effectiveType: "4g" },
    });
    expect(shouldUseStaticSlide()).toBe(false);
  });

  it("renders decorative slide 1 eagerly with fetchpriority=high and pauses cleanly", () => {
    Object.defineProperty(navigator, "connection", {
      configurable: true,
      value: { saveData: true, effectiveType: "4g" },
    });
    const { container } = render(<HeroSlideshow slides={SLIDES} paused={true} />);
    const imgs = container.querySelectorAll("img");
    expect(imgs).toHaveLength(1);
    expect(imgs[0]).toHaveAttribute("alt", "");
    expect(imgs[0]).toHaveAttribute("fetchpriority", "high");
    expect(imgs[0]).toHaveClass("hero-slide-paused");
  });

  it("removes a slide that fails to load (E42)", async () => {
    Object.defineProperty(navigator, "connection", {
      configurable: true,
      value: { saveData: true, effectiveType: "4g" },
    });
    const { container } = render(<HeroSlideshow slides={SLIDES} paused={false} />);
    const img = container.querySelector("img");
    expect(img).not.toBeNull();
    if (img) {
      fireEvent.error(img);
    }
    await waitFor(() => {
      expect(container.querySelectorAll("img")).toHaveLength(0);
    });
  });
});
