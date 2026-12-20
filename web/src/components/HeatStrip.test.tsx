import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { HeatStrip } from "./HeatStrip";
import type { HistoryNight } from "@/lib/api";

const SAMPLE_NIGHTS: HistoryNight[] = [
  {
    date: "2026-12-14",
    level: "HIGH",
    min_temp_c: 2.1,
    ground_temp_c: -0.9,
    threshold_c: 1.0,
    data_source: "recomputed",
    actions_done: 0,
    actions_total: 0,
  },
  {
    date: "2026-12-15",
    level: "WATCH",
    min_temp_c: 4.0,
    ground_temp_c: 1.5,
    threshold_c: 1.0,
    data_source: "stored",
    actions_done: 2,
    actions_total: 3,
  },
  {
    date: "2026-12-16",
    level: "LOW",
    min_temp_c: 9.5,
    ground_temp_c: 7.0,
    threshold_c: 1.0,
    data_source: "recomputed",
    actions_done: 0,
    actions_total: 0,
  },
];

describe("HeatStrip", () => {
  it("renders accessible labels, letters, and icons for every night", () => {
    render(<HeatStrip nights={SAMPLE_NIGHTS} />);
    expect(
      screen.getByLabelText("Mon 14 Dec: HIGH, minimum 2.1 °C, recomputed")
    ).toBeInTheDocument();
    expect(screen.getByLabelText("Tue 15 Dec: WATCH, minimum 4.0 °C, stored")).toBeInTheDocument();
    expect(
      screen.getByLabelText("Wed 16 Dec: LOW, minimum 9.5 °C, recomputed")
    ).toBeInTheDocument();
    expect(screen.getAllByRole("listitem")).toHaveLength(3);
  });
});
