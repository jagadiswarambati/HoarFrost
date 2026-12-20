import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { NightChart } from "./NightChart";
import type { HourlyPoint } from "@/lib/api";

const SAMPLE_INPUTS: HourlyPoint[] = [
  {
    time: "2026-12-20T22:00:00+05:30",
    temp_2m_c: 5.5,
    dew_point_c: 0.8,
    cloud_cover_pct: 10,
    wind_ms: 1.0,
  },
  {
    time: "2026-12-21T01:00:00+05:30",
    temp_2m_c: 3.7,
    dew_point_c: -0.1,
    cloud_cover_pct: 0,
    wind_ms: 0.6,
  },
  {
    time: "2026-12-21T04:00:00+05:30",
    temp_2m_c: 2.4,
    dew_point_c: -1.2,
    cloud_cover_pct: 0,
    wind_ms: 0.3,
  },
];

describe("NightChart (F2, E50)", () => {
  it("renders SVG chart and matching screen-reader table toggled via Show as table", () => {
    render(<NightChart inputs={SAMPLE_INPUTS} thresholdC={1.0} fieldPosition="low_lying" />);
    expect(
      screen.getByRole("img", { name: /Hourly ground temperature line chart/i })
    ).toBeInTheDocument();

    const rows = screen.getAllByRole("row");
    // 1 header row + 3 data rows matching SAMPLE_INPUTS
    expect(rows).toHaveLength(4);
    expect(screen.getByText("2.4 °C")).toBeInTheDocument();

    const toggle = screen.getByRole("button", { name: "Show as table" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(toggle);
    expect(screen.getByRole("button", { name: "Hide table" })).toHaveAttribute(
      "aria-expanded",
      "true"
    );
  });

  it("shows calm message when no usable hourly points exist", () => {
    render(<NightChart inputs={[]} thresholdC={1.0} fieldPosition="flat" />);
    expect(screen.getByText(/no chart is drawn tonight/i)).toBeInTheDocument();
  });
});
