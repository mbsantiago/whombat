import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vite-plus/test";

import TimeRangeInput from "./TimeRangeInput";

describe("TimeRangeInput", () => {
  it("shows both ends of the range", () => {
    render(
      <TimeRangeInput
        value={{ from: "06:30:00", to: "18:45:00" }}
        onChange={vi.fn()}
      />,
    );
    const from = screen.getByRole("group", { name: "Time of day from" });
    const to = screen.getByRole("group", { name: "Time of day to" });
    expect(from.textContent).toContain("30");
    expect(to.textContent).toContain("45");
  });

  it("clears both ends at once", () => {
    const onChange = vi.fn();
    render(
      <TimeRangeInput
        value={{ from: "06:30:00", to: "18:45:00" }}
        onChange={onChange}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Clear time of day" }));
    expect(onChange).toHaveBeenCalledWith({ from: null, to: null });
  });

  it("has no clear button when the range is empty", () => {
    render(<TimeRangeInput value={{}} onChange={vi.fn()} />);
    expect(screen.queryByRole("button", { name: /clear/i })).toBeNull();
  });

  it("says the range wraps past midnight when From is later than To", () => {
    render(
      <TimeRangeInput
        value={{ from: "22:00:00", to: "04:00:00" }}
        onChange={vi.fn()}
      />,
    );
    expect(screen.getByText("This range wraps past midnight.")).toBeTruthy();
  });

  it("does not mention midnight for an ordinary range", () => {
    render(
      <TimeRangeInput
        value={{ from: "06:00:00", to: "18:00:00" }}
        onChange={vi.fn()}
      />,
    );
    expect(screen.queryByText(/midnight/)).toBeNull();
  });
});
