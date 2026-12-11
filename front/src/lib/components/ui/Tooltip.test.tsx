import { act, fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vite-plus/test";

import Tooltip from "./Tooltip";

function setup(props: { disabled?: boolean } = {}) {
  render(
    <Tooltip tooltip="Does something" placement="bottom" {...props}>
      <button>Trigger</button>
    </Tooltip>,
  );
  return screen.getByRole("button", { name: "Trigger" });
}

const hover = (el: Element) =>
  act(() => void el.parentElement!.dispatchEvent(new MouseEvent("mouseenter")));
const unhover = (el: Element) =>
  act(() => void el.parentElement!.dispatchEvent(new MouseEvent("mouseleave")));

describe("Tooltip", () => {
  it("shows while the pointer is over the trigger", () => {
    const button = setup();
    expect(screen.queryByRole("tooltip")).toBeNull();
    hover(button);
    expect(screen.getByRole("tooltip").textContent).toBe("Does something");
    unhover(button);
    expect(screen.queryByRole("tooltip")).toBeNull();
  });

  it("hides when the trigger is clicked, until the pointer comes back", () => {
    const button = setup();
    hover(button);
    fireEvent.pointerDown(button);
    expect(screen.queryByRole("tooltip")).toBeNull();
    unhover(button);
    hover(button);
    expect(screen.getByRole("tooltip")).toBeTruthy();
  });

  it("does not show when the focus is not from the Tab key", () => {
    const button = setup();
    act(() => button.focus());
    expect(screen.queryByRole("tooltip")).toBeNull();
  });

  it("shows on keyboard focus and leaves with it", () => {
    const button = setup();
    fireEvent.keyDown(document, { key: "Tab" });
    act(() => button.focus());
    expect(screen.getByRole("tooltip")).toBeTruthy();
    act(() => button.blur());
    expect(screen.queryByRole("tooltip")).toBeNull();
  });

  it("hides on Escape", () => {
    const button = setup();
    hover(button);
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("tooltip")).toBeNull();
  });

  it("stays hidden when disabled", () => {
    const button = setup({ disabled: true });
    hover(button);
    expect(screen.queryByRole("tooltip")).toBeNull();
  });
});
