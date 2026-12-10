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

describe("AnnotationTaskFilter tag filters", () => {
  const TagSearchBar = ({
    onSelectTag,
  }: {
    onSelectTag: (tag: { key: string; value: string }) => void;
  }) => (
    <button onClick={() => onSelectTag({ key: "species", value: "owl" })}>
      pick tag
    </button>
  );

  it("sets each tag filter on its own field", () => {
    const onChangeField = vi.fn();
    render(
      <AnnotationTaskFilter
        filter={{}}
        onChangeField={onChangeField}
        TagSearchBar={TagSearchBar as any}
      />,
    );
    const buttons = screen.getAllByRole("button", { name: "pick tag" });
    expect(buttons).toHaveLength(3);
    buttons.forEach((button) => fireEvent.click(button));
    expect(onChangeField.mock.calls.map((call) => call[0])).toEqual([
      "recording_tag",
      "clip_annotation_tag",
      "sound_event_annotation_tag",
    ]);
  });
});

describe("AnnotationTaskFilter recording date and time", () => {
  it("shows the date range of the filter", () => {
    render(
      <AnnotationTaskFilter
        filter={{ recording_date: { ge: "2024-10-01", le: "2024-10-31" } }}
      />,
    );
    expect(
      screen.getByRole("group", { name: "Recording date from" }).textContent,
    ).toContain("2024");
  });

  it("sets the date filter from the calendar", async () => {
    const onChangeField = vi.fn();
    render(
      <AnnotationTaskFilter
        filter={{ recording_date: { ge: "2024-10-05", le: "2024-10-06" } }}
        onChangeField={onChangeField}
      />,
    );
    fireEvent.click(
      screen.getByRole("button", { name: /pick recording date/i }),
    );
    fireEvent.click(
      (await screen.findAllByRole("button", { name: /October 10, 2024/ }))[0],
    );
    fireEvent.click(
      (await screen.findAllByRole("button", { name: /October 12, 2024/ }))[0],
    );
    expect(onChangeField).toHaveBeenLastCalledWith("recording_date", {
      ge: "2024-10-10",
      le: "2024-10-12",
    });
  });

  it("clears the date filter when both ends are cleared", () => {
    const onClearField = vi.fn();
    render(
      <AnnotationTaskFilter
        filter={{ recording_date: { ge: "2024-10-01", le: "2024-10-31" } }}
        onClearField={onClearField}
      />,
    );
    fireEvent.click(
      screen.getByRole("button", { name: "Clear recording date" }),
    );
    expect(onClearField).toHaveBeenCalledWith("recording_date");
  });

  it("clears the time filter when both ends are cleared", () => {
    const onClearField = vi.fn();
    render(
      <AnnotationTaskFilter
        filter={{ recording_time: { ge: "22:00:00", le: "04:00:00" } }}
        onClearField={onClearField}
      />,
    );
    fireEvent.click(
      screen.getByRole("button", { name: "Clear recording time of day" }),
    );
    expect(onClearField).toHaveBeenCalledWith("recording_time");
  });

  it("explains a time range that wraps past midnight", () => {
    render(
      <AnnotationTaskFilter
        filter={{ recording_time: { ge: "22:00:00", le: "04:00:00" } }}
      />,
    );
    expect(screen.getByText("This range wraps past midnight.")).toBeTruthy();
  });
});
