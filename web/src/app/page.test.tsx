import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import HomePage from "./page";
import * as api from "@/lib/api";

const pushMock = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: pushMock }),
}));

describe("HomePage (PROMPT_POLISH 3.4, D2)", () => {
  beforeEach(() => {
    pushMock.mockReset();
    vi.restoreAllMocks();
  });

  it("renders minimal hero, no Pause button, no How it works, sample band, and Log in link", () => {
    render(<HomePage />);
    expect(
      screen.getByRole("heading", { name: "Know tonight's frost risk before dusk." })
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Try the demo" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Log in" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /pause slideshow/i })).not.toBeInTheDocument();
    expect(screen.queryByText(/how it works/i)).not.toBeInTheDocument();
    expect(screen.getByText(/FAO Frost Protection Manual/i)).toBeInTheDocument();
  });

  it("creates demo household and navigates to /tonight/?hh=...", async () => {
    const spy = vi.spyOn(api, "createHousehold").mockResolvedValue({
      household_id: "11111111-1111-4111-8111-111111111111",
    });
    render(<HomePage />);
    fireEvent.click(screen.getByRole("button", { name: "Try the demo" }));
    await waitFor(() => {
      expect(spy).toHaveBeenCalledTimes(1);
      expect(pushMock).toHaveBeenCalledWith("/tonight/?hh=11111111-1111-4111-8111-111111111111");
    });
  });

  it("shows friendly error with Retry when API is down", async () => {
    vi.spyOn(api, "createHousehold").mockRejectedValue(
      new api.ApiError(0, "network_error", "Could not reach the Hoarfrost service.", "none")
    );
    render(<HomePage />);
    fireEvent.click(screen.getByRole("button", { name: "Try the demo" }));
    expect(await screen.findByText("Could not start the demo")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Retry" })).toBeInTheDocument();
  });
});
