import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  SAVED_FARMS_KEY,
  _resetSavedFarmsCacheForTests,
  forgetAllFarms,
  forgetFarm,
  loadSavedFarms,
  renameFarm,
  saveFarm,
  useSavedFarms,
} from "./savedFarms";
import { renderHook } from "@testing-library/react";

describe("savedFarms (F6a, data minimisation, E69, E71)", () => {
  beforeEach(() => {
    window.localStorage.clear();
    _resetSavedFarmsCacheForTests();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("stores ONLY the 4 allowed keys under hoarfrost.farms.v1", () => {
    saveFarm({
      id: "11111111-1111-4111-8111-111111111111",
      first_name: "Ramesh",
      place_label: "Demo location (Churu area)",
    });
    const raw = window.localStorage.getItem(SAVED_FARMS_KEY);
    expect(raw).not.toBeNull();
    const parsed = JSON.parse(raw!) as Array<Record<string, unknown>>;
    expect(parsed).toHaveLength(1);
    expect(Object.keys(parsed[0]).sort()).toEqual([
      "first_name",
      "id",
      "last_opened",
      "place_label",
    ]);
  });

  it("supports rename (local label only), forget, and forget all", () => {
    saveFarm({
      id: "11111111-1111-4111-8111-111111111111",
      first_name: "Ramesh",
      place_label: "28.30° N, 74.96° E",
    });
    saveFarm({
      id: "22222222-2222-4222-8222-222222222222",
      first_name: "Sita",
      place_label: "26.90° N, 75.80° E",
    });
    renameFarm("11111111-1111-4111-8111-111111111111", "North field");
    expect(
      loadSavedFarms().find((f) => f.id === "11111111-1111-4111-8111-111111111111")?.first_name
    ).toBe("North field");

    forgetFarm("22222222-2222-4222-8222-222222222222");
    expect(loadSavedFarms()).toHaveLength(1);

    forgetAllFarms();
    expect(loadSavedFarms()).toHaveLength(0);
    expect(window.localStorage.getItem(SAVED_FARMS_KEY)).toBeNull();
  });

  it("falls back to in-memory list when localStorage throws (E69)", () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("SecurityError: storage disabled");
    });
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("QuotaExceededError");
    });
    _resetSavedFarmsCacheForTests();

    saveFarm({
      id: "33333333-3333-4333-8333-333333333333",
      first_name: "Asha",
      place_label: "25.00° N, 73.00° E",
    });
    const { result } = renderHook(() => useSavedFarms());
    expect(result.current.storageFallback).toBe(true);
    expect(result.current.farms).toHaveLength(1);
    expect(result.current.farms[0].first_name).toBe("Asha");
  });
});
