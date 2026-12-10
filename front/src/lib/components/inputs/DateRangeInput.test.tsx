import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vite-plus/test";

import DateRangeInput from "./DateRangeInput";

describe("DateRangeInput", () => {
  it("shows both ends of the range", () => {
    render(
      <DateRangeInput
        value={{ from: "2024-10-01", to: "2024-10-31" }}
        onChange={vi.fn()}
      />,
    );
    const from = screen.getByRole("group", { name: "Date range from" });
    const to = screen.getByRole("group", { name: "Date range to" });
    expect(from.textContent).toContain("2024");
    expect(to.textContent).toContain("2024");
  });

  it("allows a range with only an end date", () => {
    render(<DateRangeInput value={{ to: "2024-10-31" }} onChange={vi.fn()} />);
    expect(
      screen.getByRole("group", { name: "Date range to" }).textContent,
    ).toContain("2024");
    expect(
      screen.getByRole("group", { name: "Date range from" }).textContent,
    ).not.toContain("2024");
  });

  it("clears both ends at once", () => {
    const onChange = vi.fn();
    render(
      <DateRangeInput
        value={{ from: "2024-10-01", to: "2024-10-31" }}
        onChange={onChange}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Clear date range" }));
    expect(onChange).toHaveBeenCalledWith({ from: null, to: null });
  });

  it("selects a range from the calendar", async () => {
    const onChange = vi.fn();
    render(
      <DateRangeInput
        value={{ from: "2024-10-05", to: "2024-10-06" }}
        onChange={onChange}
      />,
    );
    fireEvent.click(
      screen.getByRole("button", { name: /pick date range from a calendar/i }),
    );
    const first = await screen.findAllByRole("button", {
      name: /October 10, 2024/,
    });
    fireEvent.click(first[0]);
    const second = await screen.findAllByRole("button", {
      name: /October 12, 2024/,
    });
    fireEvent.click(second[0]);
    expect(onChange).toHaveBeenLastCalledWith({
      from: "2024-10-10",
      to: "2024-10-12",
    });
  });
});
