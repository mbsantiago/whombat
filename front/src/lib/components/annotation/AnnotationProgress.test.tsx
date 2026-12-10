import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vite-plus/test";

import type { AnnotationTask } from "@/lib/types";

import AnnotationProgress from "./AnnotationProgress";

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

  it("says when the current task is outside the filters", () => {
    render(
      <AnnotationProgress {...base} currentTask={task("c")} filter={{}} />,
    );
    expect(screen.getByRole("status").textContent).toBe("Outside filters");
  });

  it("does not say so while tasks are still loading", () => {
    render(
      <AnnotationProgress
        {...base}
        tasks={[]}
        isLoading
        currentTask={task("c")}
        filter={{}}
      />,
    );
    expect(screen.queryByRole("status")).toBeNull();
  });
});
