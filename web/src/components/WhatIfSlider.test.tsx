import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { WhatIfSlider } from "./WhatIfSlider";

describe("WhatIfSlider (F2)", () => {
  it("recomputes ground temperature and level live with Explore label", () => {
    render(
      <WhatIfSlider
        baseTemp2mC={3.0}
        initialCloudPct={0}
        initialWindMs={0}
        thresholdC={1.0}
        fieldPosition="flat"
      />
    );
    expect(screen.getByText("Explore, not a forecast")).toBeInTheDocument();
    expect(
      screen.getByText("Clear, calm nights get coldest.", { exact: false })
    ).toBeInTheDocument();
    // Clear, calm: 3.0 - 3.0 = 0.0 °C (HIGH)
    expect(screen.getByText("Estimated ground: 0.0 °C")).toBeInTheDocument();
    expect(screen.getByText("High frost risk")).toBeInTheDocument();

    // Move cloud cover to 100%: 3.0 - 0.0 = 3.0 °C (LOW)
    fireEvent.change(screen.getByLabelText(/Cloud cover/i), { target: { value: "100" } });
    expect(screen.getByText("Estimated ground: 3.0 °C")).toBeInTheDocument();
    expect(screen.getByText("Low risk")).toBeInTheDocument();
  });
});
