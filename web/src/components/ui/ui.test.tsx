import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { Badge } from "./Badge";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
}));
import { Button } from "./Button";
import { Card } from "./Card";
import { Chip } from "./Chip";
import { EmptyState } from "./EmptyState";
import { ErrorState } from "./ErrorState";
import { Field } from "./Field";
import { Footer } from "./Footer";
import { LangToggle } from "./LangToggle";
import { Meter } from "./Meter";
import { NavBar } from "./NavBar";
import { PhotoCredit } from "./PhotoCredit";
import { Skeleton } from "./Skeleton";
import { Stat } from "./Stat";
import { Toast } from "./Toast";

describe("UI design system components (F0)", () => {
  beforeEach(() => {
    window.localStorage.clear();
    document.documentElement.lang = "en";
  });

  it("renders Button variants, Card, Badge, Chip, Stat, Meter, Toast, Skeleton", () => {
    render(
      <Card>
        <Button variant="primary">Go</Button>
        <Button variant="secondary">Cancel</Button>
        <Button variant="ghost">More</Button>
        <Badge level="HIGH" />
        <Chip tone="frost">Heuristic</Chip>
        <Stat label="Temp" value="2.1 °C" />
        <Meter level="WATCH" label="Frost meter" />
        <Toast tone="low">Saved</Toast>
        <Skeleton lines={2} label="Loading panel" />
      </Card>
    );
    expect(screen.getByRole("button", { name: "Go" })).toBeInTheDocument();
    expect(screen.getByText("High frost risk")).toBeInTheDocument();
    expect(screen.getByText("Heuristic")).toBeInTheDocument();
    expect(screen.getByText("2.1 °C")).toBeInTheDocument();
    expect(screen.getByRole("meter", { name: "Frost meter" })).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("Saved");
    expect(screen.getByText("Loading panel")).toBeInTheDocument();
  });

  it("renders EmptyState, ErrorState, Field, and PhotoCredit", () => {
    render(
      <div>
        <EmptyState title="No farms" message="Add a farm to begin." />
        <ErrorState title="Failed" message="Network error" requestId="req-1" />
        <Field id="crop" label="Crop" hint="Pick one" error="Required">
          <input id="crop" className="field-input" />
        </Field>
        <PhotoCredit />
      </div>
    );
    expect(screen.getByText("No farms")).toBeInTheDocument();
    expect(screen.getByText("req-1")).toBeInTheDocument();
    expect(screen.getByLabelText("Crop")).toBeInTheDocument();
    expect(screen.getByText("Required")).toBeInTheDocument();
    expect(screen.getByText(/none loaded yet/i)).toBeInTheDocument();
  });

  it("LangToggle updates <html lang> and persists in localStorage", () => {
    render(<LangToggle />);
    const hiBtn = screen.getByRole("button", { name: "हिं" });
    fireEvent.click(hiBtn);
    expect(hiBtn).toHaveAttribute("aria-pressed", "true");
    expect(document.documentElement.lang).toBe("hi");
    expect(window.localStorage.getItem("hoarfrost_lang")).toBe("hi");
  });

  it("NavBar hides unbuilt routes and toggles mobile menu disclosure", () => {
    render(<NavBar />);
    expect(screen.getByRole("link", { name: "Home" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Tonight" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "My farms" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Trends" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Advisor" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "How it works" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Sign in" })).not.toBeInTheDocument();

    const menuBtn = screen.getByRole("button", { name: "Menu" });
    expect(menuBtn).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(menuBtn);
    expect(screen.getByRole("button", { name: "Close" })).toHaveAttribute("aria-expanded", "true");
  });

  it("Footer renders honesty notice, How it works link, photo credit slot, and version", () => {
    render(<Footer />);
    expect(screen.getByText(/transparent rule-based heuristic/i)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "How it works" }).getAttribute("href")).toMatch(
      /^\/architecture\/?$/
    );
    expect(screen.getByText(/Version:/i)).toBeInTheDocument();
  });
});
