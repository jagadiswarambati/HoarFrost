import { afterEach, describe, expect, it, vi } from "vitest";
import { getTonight } from "./api";

describe("offline stale header handling (F7)", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("marks TonightResponse offline_stale when service worker serves cached data", async () => {
    const fakeHeaders = new Headers({
      "content-type": "application/json",
      "x-hoarfrost-offline-stale": "true",
      "x-hoarfrost-cached-at": "2026-12-20T10:30:00.000Z",
    });
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        headers: fakeHeaders,
        json: async () => ({ household_id: "hh-1", data_source: "cache" }),
      })
    );

    const res = await getTonight("hh-1");
    expect(res.offline_stale).toBe(true);
    expect(res.cached_at).toBe("2026-12-20T10:30:00.000Z");
  });

  it("leaves offline_stale unset for live network responses", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        headers: new Headers({ "content-type": "application/json" }),
        json: async () => ({ household_id: "hh-1", data_source: "live" }),
      })
    );

    const res = await getTonight("hh-1");
    expect(res.offline_stale).toBeUndefined();
  });
});
