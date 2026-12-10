import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vite-plus/test";

import AnnotationTaskFilter from "./AnnotationTaskFilter";

describe("AnnotationTaskFilter recording path", () => {
  it("does not apply the filter while typing", () => {
    const onChangeField = vi.fn();
    render(<AnnotationTaskFilter filter={{}} onChangeField={onChangeField} />);
    const input = screen.getByRole("searchbox");
    fireEvent.change(input, { target: { value: "north" } });
    expect((input as HTMLInputElement).value).toBe("north");
    expect(onChangeField).not.toHaveBeenCalled();
  });

  it("applies the filter when Enter is pressed", () => {
    const onChangeField = vi.fn();
    render(<AnnotationTaskFilter filter={{}} onChangeField={onChangeField} />);
    const input = screen.getByRole("searchbox");
    fireEvent.change(input, { target: { value: " north " } });
    fireEvent.keyDown(input, { key: "Enter" });
    expect(onChangeField).toHaveBeenCalledTimes(1);
    expect(onChangeField).toHaveBeenCalledWith("search_recordings", "north");
  });

  it("applies the filter when the search button is clicked", () => {
    const onChangeField = vi.fn();
    render(<AnnotationTaskFilter filter={{}} onChangeField={onChangeField} />);
    fireEvent.change(screen.getByRole("searchbox"), {
      target: { value: "north" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    expect(onChangeField).toHaveBeenCalledWith("search_recordings", "north");
  });

  it("does not apply typed text when the filter closes", () => {
    const onChangeField = vi.fn();
    const { unmount } = render(
      <AnnotationTaskFilter filter={{}} onChangeField={onChangeField} />,
    );
    fireEvent.change(screen.getByRole("searchbox"), {
      target: { value: "north" },
    });
    unmount();
    expect(onChangeField).not.toHaveBeenCalled();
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
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    expect(onClearField).toHaveBeenCalledWith("search_recordings");
  });
});
