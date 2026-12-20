import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { CropSuggestionsCard } from "./CropSuggestionsCard";
import type { CropSuggestionsResponse } from "@/lib/api";

const SAMPLE_DATA: CropSuggestionsResponse = {
  exposed: [
    {
      id: "potato",
      name_en: "Potato",
      name_hi: "आलू",
      frost_class: "sensitive",
      nights_at_or_below_threshold: 3,
      threshold_c: 1.0,
      notes_en: "Leaf foliage can be damaged quickly during radiation-frost nights.",
      notes_hi: "पाले में पत्तियों को नुकसान हो सकता है।",
      source: "https://www.fao.org/4/y7223e/y7223e00.htm",
      reviewed: false,
    },
    {
      id: "chilli",
      name_en: "Chilli",
      name_hi: "मिर्च",
      frost_class: "sensitive",
      nights_at_or_below_threshold: 3,
      threshold_c: 1.0,
      notes_en: "Tender foliage stressed near freezing.",
      notes_hi: "कोमल पत्तियों पर ठंड का असर।",
      source: "unreviewed",
      reviewed: false,
    },
  ],
  consider: [
    {
      id: "wheat",
      name_en: "Wheat",
      name_hi: "गेहूँ",
      frost_class: "hardy",
      threshold_c: -2.0,
      notes_en: "More tolerant of winter cold during vegetative stages.",
      notes_hi: "बढ़वार के समय सर्दी के प्रति अधिक सहनशील।",
      source: "https://www.fao.org/4/y7223e/y7223e00.htm",
      reviewed: false,
    },
  ],
  basis: "14 nights (model weather data, recomputed with the same rules, not sensor readings)",
  disclaimer: "Educational. Confirm with your local KVK or agriculture department.",
};

describe("CropSuggestionsCard (F5, FR-11, E66)", () => {
  it("renders exposed and hardier lists, source link, unreviewed chip, and KVK disclaimer", () => {
    render(<CropSuggestionsCard data={SAMPLE_DATA} />);
    expect(screen.getByRole("heading", { name: "Crop suggestions" })).toBeInTheDocument();
    expect(screen.getByText("Potato")).toBeInTheDocument();
    expect(screen.getByText("Wheat")).toBeInTheDocument();
    expect(screen.getByText("unreviewed")).toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: "Source" })).toHaveLength(2);
    expect(
      screen.getByText("Educational. Confirm with your local KVK or agriculture department.")
    ).toBeInTheDocument();
  });
});
