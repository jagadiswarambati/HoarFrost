import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { MonthBarChart } from "./MonthBarChart";

const SAMPLE_MONTHS = [
  {
    month: "2026-11",
    nights_high: 2,
    nights_watch: 5,
    nights_total: 30,
    coldest_c: 0.4,
    coldest_date: "2026-11-28",
    mean_min_ground_c: 4.5,
  },
  {
    month: "2026-12",
    nights_high: 7,
    nights_watch: 6,
    nights_total: 20,
    coldest_c: -1.4,
    coldest_date: "2026-12-14",
    mean_min_ground_c: 1.9,
  },
];

describe("MonthBarChart (Analytics 3.3)", () => {
  it("renders accessible monthly bars, highlights worst month, and toggles table", () => {
    render(<MonthBarChart months={SAMPLE_MONTHS} worstMonth="2026-12" />);
    expect(screen.getByLabelText("Nov 2026: 2 HIGH, 5 WATCH")).toBeInTheDocument();
    expect(screen.getByLabelText("Dec 2026: 7 HIGH, 6 WATCH")).toBeInTheDocument();

    const toggle = screen.getByRole("button", { name: "Show as table" });
    fireEvent.click(toggle);
    expect(screen.getByRole("button", { name: "Hide table" })).toBeInTheDocument();
    expect(screen.getByText("2026-12 (worst)")).toBeInTheDocument();
  });
});
