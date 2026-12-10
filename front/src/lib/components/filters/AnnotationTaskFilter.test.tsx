import { act, fireEvent, render, screen } from "@testing-library/react";
import {
  afterEach,
  beforeEach,
  describe,
  expect,
  it,
  vi,
} from "vite-plus/test";

import AnnotationTaskFilter from "./AnnotationTaskFilter";

describe("AnnotationTaskFilter recording path", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it("shows typing at once but applies only the final value", () => {
    const onChangeField = vi.fn();
    render(<AnnotationTaskFilter filter={{}} onChangeField={onChangeField} />);
    const input = screen.getByRole("searchbox");
    fireEvent.change(input, { target: { value: "n" } });
    fireEvent.change(input, { target: { value: "nor" } });
    fireEvent.change(input, { target: { value: "north" } });
    expect((input as HTMLInputElement).value).toBe("north");
    expect(onChangeField).not.toHaveBeenCalled();
    act(() => {
      vi.advanceTimersByTime(300);
    });
    expect(onChangeField).toHaveBeenCalledTimes(1);
    expect(onChangeField).toHaveBeenCalledWith("search_recordings", "north");
  });

  it("applies pending text when the filter closes before the debounce ends", () => {
    const onChangeField = vi.fn();
    const { unmount } = render(
      <AnnotationTaskFilter filter={{}} onChangeField={onChangeField} />,
    );
    fireEvent.change(screen.getByRole("searchbox"), {
      target: { value: "north" },
    });
    unmount();
    expect(onChangeField).toHaveBeenCalledWith("search_recordings", "north");
  });

  it("clears the filter immediately", () => {
    const onClearField = vi.fn();
    render(
      <AnnotationTaskFilter
        filter={{ search_recordings: "north" }}
        onClearField={onClearField}
      />,
    );
    fireEvent.change(screen.getByRole("searchbox"), { target: { value: "" } });
    act(() => {
      vi.advanceTimersByTime(300);
    });
    expect(onClearField).toHaveBeenCalledWith("search_recordings");
  });
});
