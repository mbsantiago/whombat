import { act, fireEvent, render, screen } from "@testing-library/react";
import toast from "react-hot-toast";
import { afterEach, describe, expect, it, vi } from "vite-plus/test";

import ErrorToast from "./ErrorToast";
import Notification from "./Notification";

describe("Notification", () => {
  afterEach(() => {
    act(() => toast.remove());
    vi.unstubAllGlobals();
  });

  it("renders a toast with interactive error details outside any paragraph", async () => {
    vi.stubGlobal("matchMedia", () => ({ matches: false }));
    const showDetails = vi.fn();
    render(<Notification />);
    act(() => {
      toast.error(
        <ErrorToast
          message="Error importing dataset"
          onShowDetails={showDetails}
        />,
        { duration: Infinity },
      );
    });

    const details = await screen.findByRole("button", { name: "Show Details" });
    expect(details.closest("p")).toBeNull();
    fireEvent.click(details);
    expect(showDetails).toHaveBeenCalledOnce();
  });
});
