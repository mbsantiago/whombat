import { type JSX, useState } from "react";

import { NextIcon } from "@/lib/components/icons";
import * as input from "@/lib/components/inputs";
import DateRangeInput from "@/lib/components/inputs/DateRangeInput";
import Search from "@/lib/components/inputs/Search";
import TimeRangeInput from "@/lib/components/inputs/TimeRangeInput";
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
      <div className="flex flex-row flex-wrap gap-x-4">
        <TagFilterGroup
          field="recording_tag"
          label="Recording Tag"
          help="Select a tag to select annotation tasks that were sourced from a recording with the provided tag."
          onClearField={onClearField}
          onChangeField={onChangeField}
          TagSearchBar={TagSearchBar}
        />
      </div>
      <div className="flex flex-row flex-wrap gap-x-4">
        <TagFilterGroup
          field="clip_annotation_tag"
          label="Clip Tag"
          help="Select tasks whose clip annotation has the provided tag."
          onClearField={onClearField}
          onChangeField={onChangeField}
          TagSearchBar={TagSearchBar}
        />
        <TagFilterGroup
          field="sound_event_annotation_tag"
          label="Sound Event Tag"
          help="Select tasks that have a sound event annotated with the provided tag."
          onClearField={onClearField}
          onChangeField={onChangeField}
          TagSearchBar={TagSearchBar}
        />
      </div>
      <div className="flex flex-row flex-wrap gap-x-4">
        <RecordingDateTimeFilters
          filter={filter}
          onChangeField={onChangeField}
          onClearField={onClearField}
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

type TagFilterField =
  | "recording_tag"
  | "clip_annotation_tag"
  | "sound_event_annotation_tag";

function TagFilterGroup({
  field,
  label,
  help,
  onChangeField,
  TagSearchBar,
}: {
  field: TagFilterField;
  label: string;
  help: string;
  onChangeField?: types.FilterFieldSet<types.AnnotationTaskFilter>;
  onClearField?: types.FilterFieldClear<types.AnnotationTaskFilter>;
  TagSearchBar?: (props: TagSearchBarProps) => JSX.Element;
}) {
  return (
    <input.Group name={field} label={label} help={help}>
      {TagSearchBar && (
        <TagSearchBar onSelectTag={(tag) => onChangeField?.(field, tag)} />
      )}
    </input.Group>
  );
}

function RecordingDateTimeFilters({
  filter,
  onChangeField,
  onClearField,
}: {
  filter: types.AnnotationTaskFilter;
  onChangeField?: types.FilterFieldSet<types.AnnotationTaskFilter>;
  onClearField?: types.FilterFieldClear<types.AnnotationTaskFilter>;
}) {
  return (
    <>
      <div className="w-fit [&_p]:w-0 [&_p]:min-w-full">
        <input.Group
          name="recording_date"
          label="Recording date"
          help="Select tasks whose recording was made within these dates. Either end can be left empty."
        >
          <DateRangeInput
            label="Recording date"
            value={{
              from: filter.recording_date?.ge,
              to: filter.recording_date?.le,
            }}
            onChange={({ from, to }) => {
              if (!from && !to) return onClearField?.("recording_date");
              onChangeField?.("recording_date", {
                ge: from || undefined,
                le: to || undefined,
              });
            }}
          />
        </input.Group>
      </div>
      <div className="w-fit [&_p]:w-0 [&_p]:min-w-full">
        <input.Group
          name="recording_time"
          label="Recording time of day"
          help="Select tasks whose recording was made within these hours."
        >
          <TimeRangeInput
            label="Recording time of day"
            value={{
              from: filter.recording_time?.ge,
              to: filter.recording_time?.le,
            }}
            onChange={({ from, to }) => {
              if (!from && !to) return onClearField?.("recording_time");
              onChangeField?.("recording_time", {
                ge: from || undefined,
                le: to || undefined,
              });
            }}
          />
        </input.Group>
      </div>
    </>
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
  const [seen, setSeen] = useState(value);
  if (value !== seen) {
    setSeen(value);
    setText(value);
  }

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
