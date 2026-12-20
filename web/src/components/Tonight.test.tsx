import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { CallPlayer } from "./CallPlayer";
import { ProfileCard } from "./ProfileCard";
import { TonightPanel } from "./TonightPanel";
import type { HouseholdProfile, TonightResponse } from "@/lib/api";

afterEach(() => {
  vi.restoreAllMocks();
});

const sampleProfile: HouseholdProfile = {
  household_id: "11111111-1111-4111-8111-111111111111",
  first_name: "रमेश 🌱 <script>alert(1)</script>",
  language: "hi-IN",
  lat_rounded: 28.3,
  lon_rounded: 74.96,
  crops: ["sensitive"],
  animals: ["calf"],
  heater_type: "charcoal",
  field_position: "low_lying",
  created_at: "2026-12-20T16:00:00+05:30",
};

const sampleTonight: TonightResponse = {
  household_id: sampleProfile.household_id,
  anchor_date: "2026-12-20",
  data_source: "cache",
  generated_at: "2026-12-20T16:00:00+05:30",
  model_version: "1.0.0",
  params_version: "0.1.0-heuristic",
  window_start: "2026-12-20T22:00:00+05:30",
  window_end: "2026-12-21T07:00:00+05:30",
  assessment: {
    level: "HIGH",
    worst_hour: "2026-12-21T05:00:00+05:30",
    t_ground_c: 0.2,
    t_2m_c: 3.2,
    cloud_pct: 5,
    wind_ms: 0.5,
    dew_point_c: -0.5,
    threshold_c: 1.0,
    margin_c: -0.8,
    uncertain: true,
    visible_frost_likely: true,
    cold_risk: true,
    frost_module_active: true,
    usable_hours: 9,
    window_start: "2026-12-20T22:00:00+05:30",
    window_end: "2026-12-21T07:00:00+05:30",
    rules_version: "1.0.0",
    params_version: "0.1.0-heuristic",
  },
  advice: {
    text_hi: "रमेश, आज रात पाले का खतरा है।",
    text_en: "Ramesh, frost risk is HIGH tonight.",
    actions: [],
    numbers_used: [0],
    cold_risk: true,
    hindi_reviewed: false,
    simulated: true,
  },
  warnings: ["Using cached forecast (less than 12 hours old)."],
};

describe("ProfileCard", () => {
  it("renders Devanagari, emoji, and escaped HTML safely as plain text", () => {
    render(<ProfileCard profile={sampleProfile} />);
    expect(screen.getByText("रमेश 🌱 <script>alert(1)</script>")).toBeInTheDocument();
  });
});

describe("TonightPanel", () => {
  it("renders risk level text+icon, source badge, numbers table, and IST window", () => {
    render(<TonightPanel data={sampleTonight} />);
    expect(screen.getByText("High frost risk")).toBeInTheDocument();
    expect(screen.getByText("Source: Cached forecast (< 12 h)")).toBeInTheDocument();
    expect(screen.getByText(/Heuristic estimate/i)).toBeInTheDocument();
    expect(screen.getByText("0.2 °C")).toBeInTheDocument();
    expect(screen.getByText("5 %")).toBeInTheDocument();
    expect(screen.getByText("0.5 m/s")).toBeInTheDocument();
    expect(screen.getAllByText(/IST/).length).toBeGreaterThan(0);
  });
});

describe("CallPlayer", () => {
  it("shows unavailable audio explanation while keeping Hindi and English transcripts", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          call_id: "2026-12-20-4pm-abc",
          kind: "4pm",
          text_hi: "रमेश, शाम को हल्की सिंचाई करें।",
          text_en: "Ramesh, do light irrigation this evening.",
          actions: [
            {
              action_id: "frost_light_irrigation",
              rank: 1,
              text_hi: "शाम को हल्की सिंचाई करें।",
              text_en: "Do light irrigation this evening.",
              status: "pending",
            },
          ],
          audio_url: null,
          audio_status: "unavailable",
          data_source: "cache",
          simulated: true,
          generated_at: "2026-12-20T16:00:00+05:30",
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      )
    );

    render(<CallPlayer householdId={sampleProfile.household_id} />);
    fireEvent.click(screen.getByRole("button", { name: "Play evening voice alert" }));

    expect(await screen.findByText(/Audio is unavailable right now/i)).toBeInTheDocument();
    expect(screen.getByText("रमेश, शाम को हल्की सिंचाई करें।")).toHaveAttribute("lang", "hi");
    expect(screen.getByText("Ramesh, do light irrigation this evening.")).toHaveAttribute(
      "lang",
      "en"
    );
  });

  it("handles API error with Retry button", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValueOnce(new Error("down"));
    render(<CallPlayer householdId={sampleProfile.household_id} />);
    fireEvent.click(screen.getByRole("button", { name: "Play evening voice alert" }));
    await waitFor(() => {
      expect(screen.getByRole("alert")).toBeInTheDocument();
    });
    expect(screen.getByRole("button", { name: "Retry" })).toBeInTheDocument();
  });
});
