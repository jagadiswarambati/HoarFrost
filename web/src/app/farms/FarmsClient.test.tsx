import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { FarmsClient } from "./FarmsClient";
import * as api from "@/lib/api";
import { _resetSavedFarmsCacheForTests, saveFarm } from "@/lib/savedFarms";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
}));

describe("FarmsClient (F6a, E69-E71)", () => {
  beforeEach(() => {
    window.localStorage.clear();
    _resetSavedFarmsCacheForTests();
    vi.restoreAllMocks();
  });

  it("renders active farm, renames locally, forgets, and shows expired card (E70)", async () => {
    saveFarm({
      id: "11111111-1111-4111-8111-111111111111",
      first_name: "Ramesh",
      place_label: "Demo location (Churu area)",
    });
    saveFarm({
      id: "99999999-9999-4999-8999-999999999999",
      first_name: "Old Farm",
      place_label: "27.00° N, 74.00° E",
    });

    vi.spyOn(api, "getHousehold").mockImplementation(async (id) => {
      if (id === "99999999-9999-4999-8999-999999999999") {
        throw new api.ApiError(404, "not_found", "Household not found.", "req-1");
      }
      return {
        household_id: id,
        first_name: "Ramesh",
        language: "hi-IN",
        lat_rounded: 28.3,
        lon_rounded: 74.96,
        crops: ["sensitive"],
        animals: ["calf"],
        heater_type: "charcoal",
        field_position: "low_lying",
        created_at: "2026-12-20T16:00:00+05:30",
      };
    });

    render(<FarmsClient />);
    expect(screen.getByRole("heading", { name: "My farms" })).toBeInTheDocument();
    expect(await screen.findByText("This farm has expired")).toBeInTheDocument();

    // Remove expired farm (E70)
    fireEvent.click(screen.getByRole("button", { name: "Remove" }));
    await waitFor(() => {
      expect(screen.queryByText("This farm has expired")).not.toBeInTheDocument();
    });

    // Rename local label only
    fireEvent.click(screen.getByRole("button", { name: "Rename" }));
    fireEvent.change(screen.getByLabelText(/New local label/i), {
      target: { value: "East plot" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save label" }));
    expect(screen.getByText("East plot")).toBeInTheDocument();

    // Forget all on this device (E71)
    fireEvent.click(screen.getByRole("button", { name: "Forget all on this device" }));
    expect(screen.getByText("No farms saved on this device")).toBeInTheDocument();
  });

  it("shows memory-only notice when localStorage fails (E69)", () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    _resetSavedFarmsCacheForTests();
    render(<FarmsClient />);
    expect(screen.getByText(/Browser storage is unavailable/i)).toBeInTheDocument();
  });
});
