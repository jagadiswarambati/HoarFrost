import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ModuleCard } from "./ModuleCard";

describe("ModuleCard", () => {
  it("renders module title, risk badge, reason, and Hindi/English actions", () => {
    render(
      <ModuleCard
        module={{
          name: "heater",
          level: "HIGH",
          trigger_c: 10.0,
          reason: "Solid-fuel heater (charcoal) at or below trigger (10.0 °C).",
          actions: [
            {
              id: "heater_no_closed_room",
              module: "heater",
              level: "HIGH",
              rank: 1,
              text_hi: "बंद कमरे में कोयला या अंगीठी रखकर न सोएँ।",
              text_en: "Never sleep with a charcoal or coal heater in a closed room.",
              basis: "Ventilation reminder.",
              source: "https://pmc.ncbi.nlm.nih.gov/articles/PMC5848400/",
            },
          ],
        }}
      />
    );

    expect(screen.getByRole("heading", { name: "Heater safety (8 PM)" })).toBeInTheDocument();
    expect(screen.getByText("Action needed")).toBeInTheDocument();
    expect(screen.getByText("बंद कमरे में कोयला या अंगीठी रखकर न सोएँ।")).toHaveAttribute(
      "lang",
      "hi"
    );
    expect(
      screen.getByText("Never sleep with a charcoal or coal heater in a closed room.")
    ).toHaveAttribute("lang", "en");
  });
});
