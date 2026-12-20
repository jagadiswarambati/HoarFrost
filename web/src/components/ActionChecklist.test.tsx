import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ActionChecklist } from "./ActionChecklist";

afterEach(() => {
  vi.restoreAllMocks();
});

const sampleActions = [
  {
    action_id: "frost_light_irrigation",
    rank: 1,
    text_hi: "शाम को हल्की सिंचाई करें।",
    text_en: "Do light irrigation this evening.",
    status: "pending" as const,
  },
  {
    action_id: "frost_cover_seedlings",
    rank: 2,
    text_hi: "पौधों को ढक दें।",
    text_en: "Cover seedlings.",
    status: "pending" as const,
  },
];

describe("ActionChecklist", () => {
  it("optimistically confirms Done, keeps focus, announces Saved, and updates summary", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          action_id: "frost_light_irrigation",
          status: "done",
          changed: true,
          updated_at: "2026-12-20T16:05:00+05:30",
          summary: { total: 2, done: 1, skipped: 0, pending: 1 },
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      )
    );

    render(<ActionChecklist householdId="hh-1" initialActions={sampleActions} />);
    const doneButtons = screen.getAllByRole("button", { name: /Done/i });
    doneButtons[0].focus();
    fireEvent.click(doneButtons[0]);

    expect(screen.getByText("1 of 2 actions done")).toBeInTheDocument();
    expect(doneButtons[0]).toHaveAttribute("aria-pressed", "true");
    await waitFor(() => {
      expect(screen.getByText("Saved")).toBeInTheDocument();
    });
    expect(document.activeElement).toBe(doneButtons[0]);
  });

  it("rolls back optimistic update when server returns 409 invalid_transition", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          error: {
            code: "invalid_transition",
            message: "Cannot change action from 'done' to 'skipped'.",
            request_id: "req-409",
          },
        }),
        { status: 409, headers: { "Content-Type": "application/json" } }
      )
    );

    render(
      <ActionChecklist
        householdId="hh-1"
        initialActions={[{ ...sampleActions[0], status: "done" }, sampleActions[1]]}
      />
    );
    const skipButtons = screen.getAllByRole("button", { name: /Skip/i });
    fireEvent.click(skipButtons[0]);

    expect(await screen.findByRole("alert")).toHaveTextContent(/Cannot change action/i);
    expect(screen.getAllByRole("button", { name: /Done/i })[0]).toHaveAttribute(
      "aria-pressed",
      "true"
    );
    expect(screen.getByText("1 of 2 actions done")).toBeInTheDocument();
  });
});
