import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { TrendChart } from "./TrendChart";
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
];

describe("TrendChart", () => {
  it("renders matching table data and toggles visibility", () => {
    render(<TrendChart nights={SAMPLE_NIGHTS} />);
    const toggle = screen.getByRole("button", { name: "Show as table" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");

    const table = screen.getByRole("table");
    const rows = within(table).getAllByRole("row");
    expect(rows).toHaveLength(3); // header + 2 nights
    expect(within(rows[1]).getByText("HIGH")).toBeInTheDocument();
    expect(within(rows[1]).getByText("-0.9 °C")).toBeInTheDocument();
    expect(within(rows[2]).getByText("2/3")).toBeInTheDocument();

    fireEvent.click(toggle);
    expect(screen.getByRole("button", { name: "Hide table" })).toHaveAttribute(
      "aria-expanded",
      "true"
    );
  });
});
