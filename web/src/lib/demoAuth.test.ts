import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  DEMO_AUTH_KEY,
  _resetDemoAuthForTests,
  loadDemoSession,
  signInDemo,
  signOutDemo,
} from "./demoAuth";

describe("demoAuth (D3, PROMPT_POLISH 3.5)", () => {
  beforeEach(() => {
    window.localStorage.clear();
    _resetDemoAuthForTests();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("defaults empty name to Guest, stores ONLY name and signedInAt, and logs out", () => {
    const s1 = signInDemo("");
    expect(s1.name).toBe("Guest");
    const raw = JSON.parse(window.localStorage.getItem(DEMO_AUTH_KEY) ?? "{}") as Record<
      string,
      unknown
    >;
    expect(Object.keys(raw).sort()).toEqual(["name", "signedInAt"]);

    const s2 = signInDemo("Asha Devi");
    expect(s2.name).toBe("Asha Devi");
    expect(loadDemoSession()?.name).toBe("Asha Devi");

    signOutDemo();
    expect(loadDemoSession()).toBeNull();
    expect(window.localStorage.getItem(DEMO_AUTH_KEY)).toBeNull();
  });

  it("keeps session in memory when localStorage throws", () => {
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    const s = signInDemo("Ramesh");
    expect(s.name).toBe("Ramesh");
    expect(loadDemoSession()?.name).toBe("Ramesh");
  });
});
