import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { AxiosError } from "axios";
import { beforeAll, describe, expect, it, vi } from "vite-plus/test";

import type { AnnotationTask } from "@/lib/types";

import GoToMenu from "./GoToMenu";

const uuid = "00000000-0000-4000-8000-000000000001";
const task = { uuid } as AnnotationTask;

async function openDialog(name: string) {
  fireEvent.click(screen.getByRole("button", { name: "Go to" }));
  fireEvent.click(await screen.findByRole("menuitem", { name }));
  return screen.findByRole("textbox");
}

describe("GoToMenu", () => {
  beforeAll(() => {
    // jsdom has no ResizeObserver, which the menu uses to position itself.
    vi.stubGlobal(
      "ResizeObserver",
      class {
        observe() {}
        unobserve() {}
        disconnect() {}
      },
    );
  });

  it("offers task, clip annotation and sound event annotation", async () => {
    render(<GoToMenu lookup={vi.fn()} onFound={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Go to" }));
    for (const name of ["Task", "Clip annotation", "Sound event annotation"]) {
      expect(await screen.findByRole("menuitem", { name })).toBeTruthy();
    }
  });

  it("opens the task for the UUID of a sound event annotation", async () => {
    const lookup = vi.fn().mockResolvedValue(task);
    const onFound = vi.fn();
    render(<GoToMenu lookup={lookup} onFound={onFound} />);
    const input = await openDialog("Sound event annotation");
    fireEvent.change(input, { target: { value: ` ${uuid} ` } });
    fireEvent.click(screen.getByRole("button", { name: "Go" }));
    await waitFor(() => expect(onFound).toHaveBeenCalledWith(task));
    expect(lookup).toHaveBeenCalledWith("sound_event_annotation", uuid);
  });

  it("shows an invalid UUID message without a request", async () => {
    const lookup = vi.fn();
    render(<GoToMenu lookup={lookup} onFound={vi.fn()} />);
    const input = await openDialog("Task");
    fireEvent.change(input, { target: { value: "abc" } });
    fireEvent.click(screen.getByRole("button", { name: "Go" }));
    expect((await screen.findByRole("alert")).textContent).toContain(
      "valid UUID",
    );
    expect(lookup).not.toHaveBeenCalled();
  });

  it("says a 404 is not found in this project", async () => {
    const lookup = vi.fn().mockRejectedValue(
      new AxiosError("nope", "ERR", undefined, undefined, {
        status: 404,
      } as never),
    );
    render(<GoToMenu lookup={lookup} onFound={vi.fn()} />);
    const input = await openDialog("Clip annotation");
    fireEvent.change(input, { target: { value: uuid } });
    fireEvent.click(screen.getByRole("button", { name: "Go" }));
    expect((await screen.findByRole("alert")).textContent).toContain(
      "Not found in this project",
    );
  });

  it("shows a different message for a server error", async () => {
    const lookup = vi.fn().mockRejectedValue(new AxiosError("boom"));
    render(<GoToMenu lookup={lookup} onFound={vi.fn()} />);
    const input = await openDialog("Task");
    fireEvent.change(input, { target: { value: uuid } });
    fireEvent.click(screen.getByRole("button", { name: "Go" }));
    expect((await screen.findByRole("alert")).textContent).toContain(
      "Something went wrong",
    );
  });
});
