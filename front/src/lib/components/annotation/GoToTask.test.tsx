import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { AxiosError } from "axios";
import { beforeAll, describe, expect, it, vi } from "vite-plus/test";

import type { AnnotationTask } from "@/lib/types";

import GoToTask from "./GoToTask";

const uuid = "00000000-0000-4000-8000-000000000001";
const task = { uuid } as AnnotationTask;

async function chooseKind(name: string) {
  fireEvent.click(screen.getByRole("button", { name: /Task/ }));
  fireEvent.click(await screen.findByRole("option", { name }));
}

function submit(value: string) {
  fireEvent.change(screen.getByRole("textbox"), { target: { value } });
  fireEvent.click(screen.getByRole("button", { name: "Go" }));
}

describe("GoToTask", () => {
  beforeAll(() => {
    // jsdom has no ResizeObserver, which the select uses to position itself.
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
    render(<GoToTask lookup={vi.fn()} onFound={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: /Task/ }));
    for (const name of ["Task", "Clip annotation", "Sound event annotation"]) {
      expect(await screen.findByRole("option", { name })).toBeTruthy();
    }
  });

  it("opens the task for the UUID of a sound event annotation", async () => {
    const lookup = vi.fn().mockResolvedValue(task);
    const onFound = vi.fn();
    render(<GoToTask lookup={lookup} onFound={onFound} />);
    await chooseKind("Sound event annotation");
    submit(` ${uuid} `);
    await waitFor(() => expect(onFound).toHaveBeenCalledWith(task));
    expect(lookup).toHaveBeenCalledWith("sound_event_annotation", uuid);
  });

  it("keeps the kind menu from submitting the form", () => {
    render(<GoToTask lookup={vi.fn()} onFound={vi.fn()} />);
    // A browser submits the form when a submit button is clicked, and it does
    // so when the kind menu opens, so the trigger must not be one.
    const trigger = screen.getByRole("button", { name: /Task/ });
    expect(trigger.getAttribute("type")).toBe("button");
  });

  it("does not look anything up while the field is empty", () => {
    const lookup = vi.fn();
    render(<GoToTask lookup={lookup} onFound={vi.fn()} />);
    const go = screen.getByRole("button", { name: "Go" }) as HTMLButtonElement;
    expect(go.disabled).toBe(true);
    fireEvent.submit(go.closest("form")!);
    expect(screen.queryByRole("alert")).toBeNull();
    expect(lookup).not.toHaveBeenCalled();
  });

  it("clears the message when the UUID is edited", async () => {
    render(<GoToTask lookup={vi.fn()} onFound={vi.fn()} />);
    submit("abc");
    await screen.findByRole("alert");
    fireEvent.change(screen.getByRole("textbox"), { target: { value: "" } });
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("shows an invalid UUID message without a request", async () => {
    const lookup = vi.fn();
    render(<GoToTask lookup={lookup} onFound={vi.fn()} />);
    submit("abc");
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
    render(<GoToTask lookup={lookup} onFound={vi.fn()} />);
    submit(uuid);
    expect((await screen.findByRole("alert")).textContent).toContain(
      "Not found in this project",
    );
  });

  it("shows a different message for a server error", async () => {
    const lookup = vi.fn().mockRejectedValue(new AxiosError("boom"));
    render(<GoToTask lookup={lookup} onFound={vi.fn()} />);
    submit(uuid);
    expect((await screen.findByRole("alert")).textContent).toContain(
      "Something went wrong",
    );
  });
});
