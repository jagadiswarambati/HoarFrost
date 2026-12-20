import { beforeEach, describe, expect, it } from "vitest";
import {
  NO_FLASH_THEME_SCRIPT,
  THEME_STORAGE_KEY,
  applyTheme,
  resolvePreferredTheme,
} from "./theme";

describe("theme utilities", () => {
  beforeEach(() => {
    window.localStorage.clear();
    document.documentElement.removeAttribute("data-theme");
  });

  it("persists and applies explicit light/dark theme", () => {
    applyTheme("light");
    expect(document.documentElement.getAttribute("data-theme")).toBe("light");
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe("light");
    expect(resolvePreferredTheme()).toBe("light");

    applyTheme("dark");
    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe("dark");
    expect(resolvePreferredTheme()).toBe("dark");
  });

  it("NO_FLASH_THEME_SCRIPT runs cleanly and honors localStorage", () => {
    window.localStorage.setItem(THEME_STORAGE_KEY, "light");
    new Function(NO_FLASH_THEME_SCRIPT)();
    expect(document.documentElement.getAttribute("data-theme")).toBe("light");
  });
});
