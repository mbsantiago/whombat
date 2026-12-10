import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vite-plus/test";

import AnnotationTaskFilter from "./AnnotationTaskFilter";

const TagSearchBar = ({
  onSelectTag,
}: {
  onSelectTag: (tag: { key: string; value: string }) => void;
}) => (
  <button onClick={() => onSelectTag({ key: "species", value: "owl" })}>
    pick tag
  </button>
);

function setup(filter = {}) {
  const onChangeField = vi.fn();
  const onClearField = vi.fn();
  render(
    <AnnotationTaskFilter
      filter={filter}
      onChangeField={onChangeField}
      onClearField={onClearField}
      TagSearchBar={TagSearchBar as any}
    />,
  );
  return { onChangeField, onClearField };
}

const addFilter = (name: RegExp | string) => {
  fireEvent.click(screen.getByRole("button", { name: /Add filter/ }));
  fireEvent.click(screen.getByRole("button", { name }));
};

describe("AnnotationTaskFilter chips", () => {
  it("invites the user to add a filter when none is set", () => {
    setup();
    expect(screen.getByText(/No filters yet/)).toBeTruthy();
    expect(screen.getByRole("button", { name: /Add filter/ })).toBeTruthy();
  });

  it("shows a chip for each filter in use", () => {
    setup({
      completed: false,
      clip_annotation_tag: { key: "sound", value: "weird sound" },
      search_recordings: "north",
    });
    expect(
      screen.getByRole("button", { name: "Edit Completed filter" }).textContent,
    ).toContain("No");
    expect(
      screen.getByRole("button", { name: "Edit Clip tag filter" }).textContent,
    ).toContain("sound: weird sound");
    expect(
      screen.getByRole("button", { name: "Edit Recording path filter" })
        .textContent,
    ).toContain("north");
    expect(screen.queryByText(/No filters yet/)).toBeNull();
  });

  it("describes the dates and times of a range", () => {
    setup({
      recording_date: { ge: "2024-10-01", le: "2024-10-31" },
      recording_time: { ge: "22:00:00", le: "04:00:00" },
    });
    expect(
      screen.getByRole("button", { name: "Edit Recording date filter" })
        .textContent,
    ).toMatch(/Oct.*2024/);
    expect(
      screen.getByRole("button", { name: "Edit Time of day filter" })
        .textContent,
    ).toContain("22:00 – 04:00 (past midnight)");
  });

  it("names a time range that matches a preset", () => {
    setup({ recording_time: { ge: "18:00:00", le: "06:00:00" } });
    expect(
      screen.getByRole("button", { name: "Edit Time of day filter" })
        .textContent,
    ).toContain("Night");
  });

  it("removes a filter from its chip", () => {
    const { onClearField } = setup({ completed: true });
    fireEvent.click(
      screen.getByRole("button", { name: "Remove Completed filter" }),
    );
    expect(onClearField).toHaveBeenCalledWith("completed");
  });

  it("opens the editor of a filter from its chip", () => {
    setup({ search_recordings: "north" });
    fireEvent.click(
      screen.getByRole("button", { name: "Edit Recording path filter" }),
    );
    expect((screen.getByRole("searchbox") as HTMLInputElement).value).toBe(
      "north",
    );
  });
});

describe("AnnotationTaskFilter add filter", () => {
  it("lists only the filters that are not in use", () => {
    setup({ completed: true });
    fireEvent.click(screen.getByRole("button", { name: /Add filter/ }));
    expect(screen.queryByRole("button", { name: /^Completed/ })).toBeNull();
    expect(screen.getByRole("button", { name: /^Verified/ })).toBeTruthy();
  });

  it("sets a yes or no filter", () => {
    const { onChangeField } = setup();
    addFilter(/^Completed/);
    fireEvent.click(screen.getByRole("button", { name: "Yes" }));
    expect(onChangeField).toHaveBeenCalledWith("completed", true);
  });

  it("sets each kind of tag filter on its own field", () => {
    const { onChangeField } = setup();
    for (const [name, field] of [
      [/^Recording tag/, "recording_tag"],
      [/^Clip tag/, "clip_annotation_tag"],
      [/^Sound event tag/, "sound_event_annotation_tag"],
    ] as const) {
      addFilter(name);
      fireEvent.click(screen.getByRole("button", { name: "pick tag" }));
      expect(onChangeField).toHaveBeenLastCalledWith(field, {
        key: "species",
        value: "owl",
      });
    }
  });

  it("sets a time of day from a preset", () => {
    const { onChangeField } = setup();
    addFilter(/^Time of day/);
    fireEvent.click(screen.getByRole("button", { name: /Night/ }));
    expect(onChangeField).toHaveBeenCalledWith("recording_time", {
      ge: "18:00:00",
      le: "06:00:00",
    });
  });

  it("sets a date range from a preset", () => {
    const { onChangeField } = setup();
    addFilter(/^Recording date/);
    fireEvent.click(screen.getByRole("button", { name: "Last 7 days" }));
    const [field, range] = onChangeField.mock.calls[0];
    expect(field).toBe("recording_date");
    expect(range.ge < range.le).toBe(true);
    expect(range.le).toMatch(/^\d{4}-\d{2}-\d{2}$/);
  });
});

describe("AnnotationTaskFilter recording path", () => {
  const open = (filter = {}) => {
    const mocks = setup(filter);
    if (Object.keys(filter).length === 0) addFilter(/^Recording path/);
    else
      fireEvent.click(
        screen.getByRole("button", { name: "Edit Recording path filter" }),
      );
    return { ...mocks, input: screen.getByRole("searchbox") };
  };

  it("does not apply the filter while typing", () => {
    const { onChangeField, input } = open();
    fireEvent.change(input, { target: { value: "north" } });
    expect((input as HTMLInputElement).value).toBe("north");
    expect(onChangeField).not.toHaveBeenCalled();
  });

  it("applies the filter when Enter is pressed", () => {
    const { onChangeField, input } = open();
    fireEvent.change(input, { target: { value: " north " } });
    fireEvent.keyDown(input, { key: "Enter" });
    expect(onChangeField).toHaveBeenCalledTimes(1);
    expect(onChangeField).toHaveBeenCalledWith("search_recordings", "north");
  });

  it("applies the filter when the search button is clicked", () => {
    const { onChangeField, input } = open();
    fireEvent.change(input, { target: { value: "north" } });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    expect(onChangeField).toHaveBeenCalledWith("search_recordings", "north");
  });

  it("removes the filter when submitted empty", () => {
    const { onClearField, input } = open({ search_recordings: "north" });
    fireEvent.change(input, { target: { value: "" } });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    expect(onClearField).toHaveBeenCalledWith("search_recordings");
  });
});
