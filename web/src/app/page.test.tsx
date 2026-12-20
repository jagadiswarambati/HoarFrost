import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import HomePage from "./page";

describe("HomePage (Layer 0 placeholder)", () => {
  it("renders title and honest heuristic notice", () => {
    render(<HomePage />);
    expect(screen.getByRole("heading", { name: "Hoarfrost" })).toBeInTheDocument();
    expect(screen.getByText(/transparent rule-based heuristic/i)).toBeInTheDocument();
    expect(screen.getByText(/simulated calls/i)).toBeInTheDocument();
  });
});
