import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import toast from "react-hot-toast";
import { beforeAll, describe, expect, it, vi } from "vite-plus/test";

import type { AnnotationTask } from "@/lib/types";

import AnnotationProgress from "./AnnotationProgress";

vi.mock("react-hot-toast", () => ({
  default: Object.assign(vi.fn(), { success: vi.fn() }),
}));

beforeAll(() => {
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
});

const task = (uuid: string) =>
  ({ uuid, status_badges: [], created_on: new Date() }) as AnnotationTask;

const base = { instructions: "", tasks: [task("a"), task("b")] };

describe("AnnotationProgress filters", () => {
  it("shows the number of applied filters on the Filter button", () => {
    render(
      <AnnotationProgress
        {...base}
        filter={{ search_recordings: "south" }}
        fixedFilterFields={["annotation_project"]}
      />,
    );
    expect(screen.getByLabelText("1 applied")).toBeTruthy();
  });

  it("leaves the count out when no filter is applied", () => {
    render(<AnnotationProgress {...base} filter={{}} />);
    expect(screen.queryByLabelText(/applied$/)).toBeNull();
  });

  it("lists applied filters in the filter pop-up, where they can be removed", async () => {
    const onClear = vi.fn();
    render(
      <AnnotationProgress
        {...base}
        filter={{ search_recordings: "south" }}
        onClearFilterField={onClear}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: /Filter/ }));
    expect(await screen.findByText("Applied filters")).toBeTruthy();
    expect(screen.getByText("south")).toBeTruthy();
    fireEvent.click(
      screen.getByText("south").parentElement!.querySelector("button")!,
    );
    expect(onClear).toHaveBeenCalledWith("search_recordings");
  });

  it("tells the user when a task opened by UUID is outside the filters", async () => {
    const onGoToTask = vi.fn();
    const found = task("c");
    render(
      <AnnotationProgress
        {...base}
        filter={{}}
        onGoToTask={onGoToTask}
        onLookupTask={vi.fn().mockResolvedValue(found)}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Go to" }));
    fireEvent.change(await screen.findByRole("textbox"), {
      target: { value: "00000000-0000-4000-8000-00000000000c" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Go" }));
    await waitFor(() => expect(onGoToTask).toHaveBeenCalledWith(found));
    expect(toast).toHaveBeenCalledWith(
      "This task is outside the current filters.",
    );
  });
});

describe("AnnotationProgress sorting", () => {
  const sort = { key: "created_on", descending: true, seed: 0 } as const;

  it("has no Sort button when the order cannot be changed", () => {
    render(<AnnotationProgress {...base} />);
    expect(screen.queryByRole("button", { name: /Sort/ })).toBeNull();
  });

  it("shows the current order on the Sort button", () => {
    render(<AnnotationProgress {...base} sort={sort} onChangeSort={vi.fn()} />);
    expect(screen.getByRole("button", { name: /Sort/ }).textContent).toContain(
      "Creation date",
    );
  });

  it("changes the order from the Sort pop-up", async () => {
    const onChangeSort = vi.fn();
    render(
      <AnnotationProgress {...base} sort={sort} onChangeSort={onChangeSort} />,
    );
    fireEvent.click(screen.getByRole("button", { name: /Sort/ }));
    fireEvent.click(await screen.findByLabelText(/Recording date/));
    expect(onChangeSort).toHaveBeenCalledWith({
      key: "recording_date",
      descending: true,
      seed: 0,
    });
  });
});
