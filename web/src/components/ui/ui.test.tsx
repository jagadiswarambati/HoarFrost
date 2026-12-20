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
import { ThemeToggle } from "./ThemeToggle";
import { Toast } from "./Toast";

describe("UI design system components (F0 + Polish)", () => {
  beforeEach(() => {
    window.localStorage.clear();
    document.documentElement.lang = "en";
    document.documentElement.setAttribute("data-theme", "dark");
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

  it("ThemeToggle toggles data-theme, aria-pressed, and persists in localStorage", () => {
    render(<ThemeToggle />);
    const btn = screen.getByRole("button", { name: "Dark theme" });
    expect(btn).toHaveAttribute("aria-pressed", "true");
    fireEvent.click(btn);
    expect(document.documentElement.getAttribute("data-theme")).toBe("light");
    expect(window.localStorage.getItem("hoarfrost.theme.v1")).toBe("light");
    expect(screen.getByRole("button", { name: "Light theme" })).toHaveAttribute(
      "aria-pressed",
      "false"
    );
  });

  it("NavBar renders wordmark and ThemeToggle without How it works", () => {
    render(<NavBar />);
    expect(screen.getByRole("link", { name: "Hoarfrost" })).toHaveAttribute("href", "/");
    expect(screen.getByRole("button", { name: "Dark theme" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "How it works" })).not.toBeInTheDocument();
  });

  it("Footer renders honesty notice, photo credit slot, and version without How it works", () => {
    render(<Footer />);
    expect(screen.getByText(/transparent rule-based heuristic/i)).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "How it works" })).not.toBeInTheDocument();
    expect(screen.getByText(/Version:/i)).toBeInTheDocument();
  });
});
