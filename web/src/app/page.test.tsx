import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import HomePage from "./page";

const pushMock = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: pushMock }),
}));

afterEach(() => {
  vi.restoreAllMocks();
  pushMock.mockReset();
});

describe("HomePage (judge path)", () => {
  it("renders pitch, honest heuristic notice, and Try the demo button", () => {
    render(<HomePage />);
    expect(
      screen.getByRole("heading", { name: /Tonight's cold, handled before dusk/i })
    ).toBeInTheDocument();
    expect(screen.getByText(/Heuristic estimate, not a validated agronomic model/i)).toBeVisible();
    expect(screen.getByRole("button", { name: "Try the demo" })).toBeInTheDocument();
  });

  it("creates demo household and navigates to /tonight/?hh=...", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(JSON.stringify({ household_id: "11111111-1111-4111-8111-111111111111" }), {
        status: 201,
        headers: { "Content-Type": "application/json" },
      })
    );
    render(<HomePage />);
    fireEvent.click(screen.getByRole("button", { name: "Try the demo" }));
    await waitFor(() => {
      expect(pushMock).toHaveBeenCalledWith("/tonight/?hh=11111111-1111-4111-8111-111111111111");
    });
  });

  it("shows friendly error with Retry when API is down", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValueOnce(new Error("offline"));
    render(<HomePage />);
    fireEvent.click(screen.getByRole("button", { name: "Try the demo" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/Could not reach the Hoarfrost/i);
    expect(screen.getByRole("button", { name: "Retry" })).toBeInTheDocument();
  });
});
