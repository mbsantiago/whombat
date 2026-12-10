import { type JSX, useEffect, useState } from "react";

import { NextIcon } from "@/lib/components/icons";
import * as input from "@/lib/components/inputs";
import Search from "@/lib/components/inputs/Search";
import * as ui from "@/lib/components/ui";
import type * as types from "@/lib/types";

import { TagSearchBarProps } from "../tags/TagSearchBar";

export default function AnnotationTaskFilter({
  filter,
  onChangeField,
  onClearField,
  TagSearchBar,
}: {
  filter: types.AnnotationTaskFilter;
  onChangeField?: types.FilterFieldSet<types.AnnotationTaskFilter>;
  onClearField?: types.FilterFieldClear<types.AnnotationTaskFilter>;
  TagSearchBar?: (props: TagSearchBarProps) => JSX.Element;
}) {
  return (
    <ui.Card>
      <div className="flex flex-row flex-wrap">
        <TaskStatusFilters
          filter={filter}
          onClearField={onClearField}
          onChangeField={onChangeField}
        />
      </div>
      <div className="flex flex-row flex-wrap">
        <RecordingTagFilter
          filter={filter}
          onClearField={onClearField}
          onChangeField={onChangeField}
          TagSearchBar={TagSearchBar}
        />
      </div>
      <div className="flex flex-row flex-wrap">
        <RecordingPathFilter
          value={filter.search_recordings ?? ""}
          onChangeField={onChangeField}
          onClearField={onClearField}
        />
      </div>
    </ui.Card>
  );
}

function TaskStatusFilters({
  filter,
  onChangeField,
  onClearField,
}: {
  filter: types.AnnotationTaskFilter;
  onChangeField?: types.FilterFieldSet<types.AnnotationTaskFilter>;
  onClearField?: types.FilterFieldClear<types.AnnotationTaskFilter>;
}) {
  return (
    <div className="flex flex-row gap-4">
      <input.Group name="complete" label="Completed">
        <input.ToggleButton
          checked={filter.completed}
          onChange={(complete) => onChangeField?.("completed", complete)}
          onClear={() => onClearField?.("completed")}
        />
      </input.Group>
      <input.Group name="issues" label="Has issues">
        <input.ToggleButton
          checked={filter.rejected}
          onChange={(complete) => onChangeField?.("rejected", complete)}
          onClear={() => onClearField?.("rejected")}
        />
      </input.Group>
      <input.Group name="verified" label="Is verified">
        <input.ToggleButton
          checked={filter.verified}
          onChange={(complete) => onChangeField?.("verified", complete)}
          onClear={() => onClearField?.("verified")}
        />
      </input.Group>
    </div>
  );
}

function RecordingTagFilter({
  filter,
  onChangeField,
  onClearField,
  TagSearchBar,
  ...props
}: {
  filter: types.AnnotationTaskFilter;
  onChangeField?: types.FilterFieldSet<types.AnnotationTaskFilter>;
  onClearField?: types.FilterFieldClear<types.AnnotationTaskFilter>;
  TagSearchBar?: (props: TagSearchBarProps) => JSX.Element;
} & Omit<TagSearchBarProps, "onSelectTag">) {
  return (
    <div className="flex flex-row gap-4">
      <input.Group
        name="recording_tag"
        label="Recording Tag"
        help="Select a tag to select annotation tasks that were sourced from a recording with the provided tag."
      >
        {TagSearchBar && (
          <TagSearchBar
            onSelectTag={(tag) => onChangeField?.("recording_tag", tag)}
            {...props}
          />
        )}
      </input.Group>
    </div>
  );
}

function RecordingPathFilter({
  value,
  onChangeField,
  onClearField,
}: {
  value: string;
  onChangeField?: types.FilterFieldSet<types.AnnotationTaskFilter>;
  onClearField?: types.FilterFieldClear<types.AnnotationTaskFilter>;
}) {
  const [text, setText] = useState(value);

  // Follow the filter when it changes elsewhere, e.g. a badge was removed.
  useEffect(() => setText(value), [value]);

  // The filter only changes on an explicit submit (Enter or the Go button).
  const submit = () => {
    const next = text.trim();
    if (next) onChangeField?.("search_recordings", next);
    else onClearField?.("search_recordings");
  };

  return (
    <input.Group
      name="recording_path"
      label="Recording path"
      help="Show tasks whose dataset recording path contains this text. Case is ignored. Press Enter or the arrow button to apply."
    >
      <div className="flex flex-row items-stretch">
        <div className="grow [&_input]:rounded-r-none">
          <Search
            label="Recording path"
            placeholder="Search recording paths..."
            value={text}
            onChange={setText}
            onSubmit={submit}
            onClear={() => {
              // Clearing applies at once.
              setText("");
              onClearField?.("search_recordings");
            }}
          />
        </div>
        <ui.Button
          type="button"
          variant="primary"
          className="-ml-px rounded-l-none"
          aria-label="Search"
          title="Search"
          onClick={submit}
        >
          <NextIcon className="w-5 h-5" />
        </ui.Button>
      </div>
    </input.Group>
  );
}
