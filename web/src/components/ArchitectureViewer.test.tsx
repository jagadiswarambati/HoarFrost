import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ArchitectureViewer, type ArchitectureIndex } from "./ArchitectureViewer";

const fixtureIndex: ArchitectureIndex = {
  architecture_sha256: "abc123",
  generated_at_commit: "f13c6e3",
  diagrams: [
    {
      file: "01-system-context.svg",
      title: "1. System context",
      summary: "Shows built AWS services in ap-south-1.",
      steps: ["Browser calls API Gateway.", "API Gateway invokes Lambda."],
    },
  ],
};

describe("ArchitectureViewer", () => {
  it("renders heading, sections, commit metadata, TOC, diagram alt text, and expandable text version", () => {
    render(<ArchitectureViewer data={fixtureIndex} />);
    expect(
      screen.getByRole("heading", { name: "System design and operating limits" })
    ).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /1\. About the project/i })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /2\. Evening workflow/i })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /7\. Honesty and limits/i })).toBeInTheDocument();
    expect(screen.getByText(/f13c6e3/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "1. System context" })).toHaveAttribute(
      "href",
      "#diagram-01-system-context"
    );
    const img = screen.getByRole("img", { name: "Shows built AWS services in ap-south-1." });
    expect(img).toHaveAttribute("src", "/architecture/01-system-context.svg");
    expect(screen.getByText("Text version")).toBeInTheDocument();
    expect(screen.getByText("Browser calls API Gateway.")).toBeInTheDocument();
  });

  it("shows the text version automatically when a diagram image fails to load (E37)", () => {
    render(<ArchitectureViewer data={fixtureIndex} />);
    const img = screen.getByRole("img", { name: "Shows built AWS services in ap-south-1." });
    fireEvent.error(img);
    expect(
      screen.getByText(/Diagram image could not load; showing the text version below/i)
    ).toBeInTheDocument();
    expect(screen.getByText("API Gateway invokes Lambda.")).toBeVisible();
  });
});
