import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vite-plus/test";

import { DEFAULT_TASK_SORT, type TaskSort } from "@/lib/utils/taskSort";

import TaskSortMenu from "./TaskSortMenu";

const ascending: TaskSort = {
  key: "recording_date",
  descending: false,
  seed: 0,
};

describe("TaskSortMenu", () => {
  it("offers every way to order the tasks", () => {
    render(<TaskSortMenu sort={DEFAULT_TASK_SORT} onChange={vi.fn()} />);
    expect(
      screen.getAllByRole("radio").map((r) => r.closest("label")?.textContent),
    ).toEqual([
      expect.stringContaining("Creation date"),
      expect.stringContaining("Completion date"),
      expect.stringContaining("Recording date"),
      expect.stringContaining("Random"),
    ]);
  });

  it("marks the current order", () => {
    render(<TaskSortMenu sort={ascending} onChange={vi.fn()} />);
    const checked = screen
      .getAllByRole("radio")
      .filter((r) => (r as HTMLInputElement).checked);
    expect(checked).toHaveLength(1);
    expect(checked[0].closest("label")?.textContent).toContain(
      "Recording date",
    );
  });

  it("changes the key and keeps the direction", () => {
    const onChange = vi.fn();
    render(<TaskSortMenu sort={ascending} onChange={onChange} />);
    fireEvent.click(screen.getByLabelText(/Completion date/));
    expect(onChange).toHaveBeenCalledWith({
      key: "completed_on",
      descending: false,
      seed: 0,
    });
  });

  it("gives the random order a seed the first time it is picked", () => {
    const onChange = vi.fn();
    render(<TaskSortMenu sort={DEFAULT_TASK_SORT} onChange={onChange} />);
    fireEvent.click(screen.getByLabelText(/Random/));
    const next = onChange.mock.calls[0][0] as TaskSort;
    expect(next.key).toBe("random");
    expect(next.seed).toBeGreaterThan(0);
  });

  it("reverses the order from the direction buttons", () => {
    const onChange = vi.fn();
    render(<TaskSortMenu sort={ascending} onChange={onChange} />);
    fireEvent.click(screen.getByRole("button", { name: "Descending" }));
    expect(onChange).toHaveBeenCalledWith({ ...ascending, descending: true });
  });

  it("shows which direction is active", () => {
    render(<TaskSortMenu sort={ascending} onChange={vi.fn()} />);
    expect(
      screen
        .getByRole("button", { name: "Ascending" })
        .getAttribute("aria-pressed"),
    ).toBe("true");
    expect(
      screen
        .getByRole("button", { name: "Descending" })
        .getAttribute("aria-pressed"),
    ).toBe("false");
  });

  it("offers a reshuffle instead of a direction for the random order", () => {
    render(
      <TaskSortMenu
        sort={{ key: "random", descending: true, seed: 5 }}
        onChange={vi.fn()}
      />,
    );
    expect(screen.getByRole("button", { name: "Reshuffle" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Ascending" })).toBeNull();
  });

  it("reshuffles with a new seed and keeps the order otherwise", () => {
    const onChange = vi.fn();
    const sort: TaskSort = { key: "random", descending: false, seed: 5 };
    render(<TaskSortMenu sort={sort} onChange={onChange} />);
    vi.spyOn(Math, "random").mockReturnValue(0.5);
    fireEvent.click(screen.getByRole("button", { name: "Reshuffle" }));
    vi.restoreAllMocks();
    const next = onChange.mock.calls[0][0] as TaskSort;
    expect(next.key).toBe("random");
    expect(next.seed).not.toBe(5);
  });
});
