import { type JSX, type ReactNode, useState } from "react";

import { BooleanFilter } from "@/lib/components/filters/Filters";
import {
  AddIcon,
  CloseIcon,
  DateIcon,
  NeedsReviewIcon,
  NextIcon,
  SearchIcon,
  TagIcon,
  TimeIcon,
  VerifiedIcon,
  CompleteIcon,
} from "@/lib/components/icons";
import DateRangeInput from "@/lib/components/inputs/DateRangeInput";
import Search from "@/lib/components/inputs/Search";
import TimeRangeInput from "@/lib/components/inputs/TimeRangeInput";
import Button from "@/lib/components/ui/Button";
import {
  FLOATING_SURFACE,
  TEXT_PRIMARY,
  FLOATING_TEXT_SECONDARY,
} from "@/lib/components/ui/surfaces";
import type * as types from "@/lib/types";
import {
  DATE_PRESETS,
  TIME_OF_DAY_PRESETS,
  describeRange,
  lastDays,
} from "@/lib/utils/ranges";

import { TagSearchBarProps } from "../tags/TagSearchBar";

type Filter = types.AnnotationTaskFilter;
type FieldKey =
  | "completed"
  | "rejected"
  | "verified"
  | "recording_tag"
  | "clip_annotation_tag"
  | "sound_event_annotation_tag"
  | "recording_date"
  | "recording_time"
  | "search_recordings";

type EditorProps = {
  filter: Filter;
  onChangeField?: types.FilterFieldSet<Filter>;
  onClearField?: types.FilterFieldClear<Filter>;
  TagSearchBar?: (props: TagSearchBarProps) => JSX.Element;
  /** Close the pop-up that holds the editor. */
  close: () => void;
};

type Section = "Task status" | "Tags" | "Recording";

type FieldDef = {
  key: FieldKey;
  /** The group the filter belongs to in the "Add filter" list. */
  section: Section;
  /** What the filter is called, in the "Add filter" list and on its chip. */
  label: string;
  /** A one-line description shown in the "Add filter" list. */
  description: string;
  icon: ReactNode;
  /** The value as text for the chip, or `null` when the filter is not set. */
  summary: (filter: Filter) => string | null;
  Editor: (props: EditorProps) => JSX.Element;
};

const iconClass = "w-5 h-5 shrink-0 text-stone-500";

function tagSummary(tag?: { key: string; value: string } | null) {
  return tag == null ? null : `${tag.key}: ${tag.value}`;
}

function YesNoEditor({
  field,
  value,
  onChangeField,
  onClearField,
  close,
}: {
  field: "completed" | "rejected" | "verified";
  value?: boolean;
  onChangeField?: EditorProps["onChangeField"];
  onClearField?: EditorProps["onClearField"];
  close: () => void;
}) {
  return (
    <BooleanFilter
      value={value}
      onChange={(option) => {
        if (value === option) onClearField?.(field);
        else onChangeField?.(field, option);
        close();
      }}
    />
  );
}

function TagEditor({
  field,
  onChangeField,
  TagSearchBar,
  close,
}: {
  field: "recording_tag" | "clip_annotation_tag" | "sound_event_annotation_tag";
} & EditorProps) {
  if (TagSearchBar == null) return <p>Tags are not available.</p>;
  return (
    <TagSearchBar
      onSelectTag={(tag) => {
        onChangeField?.(field, tag);
        close();
      }}
    />
  );
}

function PresetButtons({
  presets,
}: {
  presets: { label: string; hint?: string; onPick: () => void }[];
}) {
  return (
    <div className="flex flex-row flex-wrap gap-2">
      {presets.map((preset) => (
        <Button
          key={preset.label}
          type="button"
          variant="secondary"
          mode="outline"
          padding="py-1 px-2.5"
          onClick={preset.onPick}
        >
          <span className="text-sm">
            {preset.label}
            {preset.hint && (
              <span className={`ml-1 text-xs ${FLOATING_TEXT_SECONDARY}`}>
                {preset.hint}
              </span>
            )}
          </span>
        </Button>
      ))}
    </div>
  );
}

function DateEditor({
  filter,
  onChangeField,
  onClearField,
  close,
}: EditorProps) {
  const apply = (range: { ge?: string; le?: string }) => {
    if (!range.ge && !range.le) onClearField?.("recording_date");
    else onChangeField?.("recording_date", range);
  };
  return (
    <div className="flex flex-col gap-3">
      <PresetButtons
        presets={DATE_PRESETS.map((preset) => ({
          label: preset.label,
          onPick: () => {
            apply(lastDays(preset.days));
            close();
          },
        }))}
      />
      <DateRangeInput
        label="Recording date"
        value={{
          from: filter.recording_date?.ge,
          to: filter.recording_date?.le,
        }}
        onChange={({ from, to }) =>
          apply({ ge: from || undefined, le: to || undefined })
        }
      />
      <p className={`text-xs ${FLOATING_TEXT_SECONDARY}`}>
        Either end can be left empty.
      </p>
    </div>
  );
}

function TimeEditor({
  filter,
  onChangeField,
  onClearField,
  close,
}: EditorProps) {
  const apply = (range: { ge?: string; le?: string }) => {
    if (!range.ge && !range.le) onClearField?.("recording_time");
    else onChangeField?.("recording_time", range);
  };
  return (
    <div className="flex flex-col gap-3">
      <PresetButtons
        presets={TIME_OF_DAY_PRESETS.map((preset) => ({
          label: preset.label,
          hint: `${preset.ge.slice(0, 5)}–${preset.le.slice(0, 5)}`,
          onPick: () => {
            apply({ ge: preset.ge, le: preset.le });
            close();
          },
        }))}
      />
      <TimeRangeInput
        label="Recording time of day"
        value={{
          from: filter.recording_time?.ge,
          to: filter.recording_time?.le,
        }}
        onChange={({ from, to }) =>
          apply({ ge: from || undefined, le: to || undefined })
        }
      />
    </div>
  );
}

function PathEditor({
  filter,
  onChangeField,
  onClearField,
  close,
}: EditorProps) {
  const [text, setText] = useState(filter.search_recordings ?? "");
  // Nothing is applied while typing: only Enter or the arrow button submit.
  const submit = () => {
    const next = text.trim();
    if (next) onChangeField?.("search_recordings", next);
    else onClearField?.("search_recordings");
    close();
  };
  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-row items-stretch">
        <div className="grow [&_input]:rounded-r-none">
          <Search
            label="Recording path"
            placeholder="Part of a recording path..."
            value={text}
            onChange={setText}
            onSubmit={submit}
            onClear={() => setText("")}
          />
        </div>
        <Button
          type="button"
          variant="primary"
          className="-ml-px rounded-l-none"
          aria-label="Search"
          title="Search"
          onClick={submit}
        >
          <NextIcon className="w-5 h-5" />
        </Button>
      </div>
      <p className={`text-xs ${FLOATING_TEXT_SECONDARY}`}>
        Case is ignored. Press Enter or the arrow to apply.
      </p>
    </div>
  );
}

const FIELDS: FieldDef[] = [
  {
    key: "completed",
    section: "Task status",
    label: "Completed",
    description: "Whether the task was marked as completed",
    icon: <CompleteIcon className={iconClass} />,
    summary: (f) => (f.completed == null ? null : f.completed ? "Yes" : "No"),
    Editor: (props) => (
      <YesNoEditor
        {...props}
        field="completed"
        value={props.filter.completed}
      />
    ),
  },
  {
    key: "rejected",
    section: "Task status",
    label: "Has issues",
    description: "Tasks marked as having issues that need review",
    icon: <NeedsReviewIcon className={iconClass} />,
    summary: (f) => (f.rejected == null ? null : f.rejected ? "Yes" : "No"),
    Editor: (props) => (
      <YesNoEditor {...props} field="rejected" value={props.filter.rejected} />
    ),
  },
  {
    key: "verified",
    section: "Task status",
    label: "Verified",
    description: "Whether the task was verified by a reviewer",
    icon: <VerifiedIcon className={iconClass} />,
    summary: (f) => (f.verified == null ? null : f.verified ? "Yes" : "No"),
    Editor: (props) => (
      <YesNoEditor {...props} field="verified" value={props.filter.verified} />
    ),
  },
  {
    key: "recording_tag",
    section: "Tags",
    label: "Recording tag",
    description: "Tags on the recording the clip comes from",
    icon: <TagIcon className={iconClass} />,
    summary: (f) => tagSummary(f.recording_tag),
    Editor: (props) => <TagEditor {...props} field="recording_tag" />,
  },
  {
    key: "clip_annotation_tag",
    section: "Tags",
    label: "Clip tag",
    description: "Tags added to the clip annotation of the task",
    icon: <TagIcon className={iconClass} />,
    summary: (f) => tagSummary(f.clip_annotation_tag),
    Editor: (props) => <TagEditor {...props} field="clip_annotation_tag" />,
  },
  {
    key: "sound_event_annotation_tag",
    section: "Tags",
    label: "Sound event tag",
    description: "Tags on any sound event annotated in the task",
    icon: <TagIcon className={iconClass} />,
    summary: (f) => tagSummary(f.sound_event_annotation_tag),
    Editor: (props) => (
      <TagEditor {...props} field="sound_event_annotation_tag" />
    ),
  },
  {
    key: "recording_date",
    section: "Recording",
    label: "Recording date",
    description: "When the recording was made",
    icon: <DateIcon className={iconClass} />,
    summary: (f) => describeRange(f.recording_date),
    Editor: DateEditor,
  },
  {
    key: "recording_time",
    section: "Recording",
    label: "Time of day",
    description: "The hours the recording was made, e.g. night",
    icon: <TimeIcon className={iconClass} />,
    summary: (f) => {
      const range = describeRange(f.recording_time, { time: true });
      const preset = TIME_OF_DAY_PRESETS.find(
        (p) => p.ge === f.recording_time?.ge && p.le === f.recording_time?.le,
      );
      return preset == null
        ? range
        : `${preset.label} (${range?.replace(" (past midnight)", "")})`;
    },
    Editor: TimeEditor,
  },
  {
    key: "search_recordings",
    section: "Recording",
    label: "Recording path",
    description: "Recordings whose path contains some text",
    icon: <SearchIcon className={iconClass} />,
    summary: (f) => f.search_recordings || null,
    Editor: PathEditor,
  },
];

/** The filters the menu can set, in the order they are listed. */
export const TASK_FILTER_FIELDS: string[] = FIELDS.map((field) => field.key);

const SECTIONS: Section[] = ["Task status", "Tags", "Recording"];

/**
 * The card that holds an editor or the list of filters. It floats over the
 * menu, like a card stacked on top of it, instead of making the menu taller.
 * It has the same surface as the menu, so the shadow and ring set it apart.
 */
const panelClass = `p-3 ${FLOATING_SURFACE}`;

function EditorPanel({
  field,
  back,
  ...props
}: EditorProps & { field: FieldDef; back?: () => void }) {
  return (
    <div className={`${panelClass} flex flex-col gap-3`}>
      <div className="flex flex-row gap-2 items-center">
        {back && (
          <button
            type="button"
            className={`text-sm ${FLOATING_TEXT_SECONDARY} hover:underline`}
            onClick={back}
          >
            ← Back
          </button>
        )}
        <h4 className={`font-medium ${TEXT_PRIMARY}`}>{field.label}</h4>
      </div>
      <field.Editor {...props} />
    </div>
  );
}

function FilterChip({
  field,
  summary,
  selected,
  onEdit,
  onClear,
}: {
  field: FieldDef;
  summary: string;
  selected: boolean;
  onEdit: () => void;
  onClear: () => void;
}) {
  return (
    <span
      className={`inline-flex items-center rounded-full ring-1 ring-inset text-emerald-900 ring-emerald-500/30 dark:text-emerald-100 ${
        selected
          ? "bg-emerald-100 dark:bg-emerald-900"
          : "bg-emerald-50 dark:bg-emerald-950"
      }`}
    >
      <button
        type="button"
        className="inline-flex gap-1.5 items-center py-1 pr-1 pl-3 text-sm rounded-l-full hover:bg-emerald-100 dark:hover:bg-emerald-900"
        aria-label={`Edit ${field.label} filter`}
        aria-expanded={selected}
        onClick={onEdit}
      >
        <span className="font-medium">{field.label}:</span>
        <span>{summary}</span>
      </button>
      <button
        type="button"
        className="p-1.5 mr-1 rounded-full hover:bg-emerald-200 dark:hover:bg-emerald-800"
        aria-label={`Remove ${field.label} filter`}
        onClick={onClear}
      >
        <CloseIcon className="w-3.5 h-3.5" />
      </button>
    </span>
  );
}

function FieldList({
  available,
  onPick,
}: {
  available: FieldDef[];
  onPick: (field: FieldDef) => void;
}) {
  return (
    <div
      className={`${panelClass} flex flex-col gap-1 p-2 max-h-[70vh] overflow-y-auto`}
    >
      {SECTIONS.map((section) => {
        const fields = available.filter((f) => f.section === section);
        if (fields.length === 0) return null;
        return (
          <div key={section} role="group" aria-label={section}>
            <h4
              className={`px-3 pt-2 pb-1 text-xs font-semibold tracking-wide uppercase ${FLOATING_TEXT_SECONDARY}`}
            >
              {section}
            </h4>
            {fields.map((field) => (
              <button
                key={field.key}
                type="button"
                className="flex flex-row gap-3 items-center py-2 px-3 w-full text-left rounded-md hover:bg-stone-200 dark:hover:bg-stone-600"
                onClick={() => onPick(field)}
              >
                {field.icon}
                <span className="flex flex-col">
                  <span className={`font-medium ${TEXT_PRIMARY}`}>
                    {field.label}
                  </span>
                  <span className={`text-xs ${FLOATING_TEXT_SECONDARY}`}>
                    {field.description}
                  </span>
                </span>
              </button>
            ))}
          </div>
        );
      })}
    </div>
  );
}

/** What is open below the chips: the list of filters to add, or one editor. */
type View =
  | { kind: "list" }
  | { kind: "editor"; field: FieldDef; added: boolean };

/**
 * The filters of the annotation tasks. Only the filters in use are shown, as
 * chips that can be edited or removed, and new ones are added from a list.
 * The list and the editors open below the chips, inside the same menu.
 */
export default function AnnotationTaskFilter({
  filter,
  onChangeField,
  onClearField,
  TagSearchBar,
}: {
  filter: Filter;
  onChangeField?: types.FilterFieldSet<Filter>;
  onClearField?: types.FilterFieldClear<Filter>;
  TagSearchBar?: (props: TagSearchBarProps) => JSX.Element;
}) {
  const [view, setView] = useState<View | null>(null);
  const active = FIELDS.map((field) => ({
    field,
    summary: field.summary(filter),
  })).filter((item) => item.summary != null);
  const available = FIELDS.filter((field) => field.summary(filter) == null);
  const editing = view?.kind === "editor" ? view.field : null;

  return (
    <div className="flex flex-col gap-3">
      <div className="relative flex flex-row flex-wrap gap-2 items-center">
        {active.map(({ field, summary }) => (
          <FilterChip
            key={field.key}
            field={field}
            summary={summary as string}
            selected={editing?.key === field.key}
            onEdit={() =>
              setView(
                editing?.key === field.key
                  ? null
                  : { kind: "editor", field, added: false },
              )
            }
            onClear={() => {
              if (editing?.key === field.key) setView(null);
              onClearField?.(field.key);
            }}
          />
        ))}
        <Button
          type="button"
          variant="secondary"
          mode="outline"
          padding="py-1 px-3"
          disabled={available.length === 0}
          aria-expanded={view?.kind === "list"}
          onClick={() =>
            setView(view?.kind === "list" ? null : { kind: "list" })
          }
        >
          <span className="inline-flex gap-1.5 items-center text-sm">
            <AddIcon className="w-4 h-4" />
            Add filter
          </span>
        </Button>
        {view != null && (
          <div className="absolute inset-x-3 top-full z-10 mt-1">
            {view.kind === "list" ? (
              <FieldList
                available={available}
                onPick={(field) =>
                  setView({ kind: "editor", field, added: true })
                }
              />
            ) : (
              <EditorPanel
                key={view.field.key}
                field={view.field}
                filter={filter}
                onChangeField={onChangeField}
                onClearField={onClearField}
                TagSearchBar={TagSearchBar}
                back={view.added ? () => setView({ kind: "list" }) : undefined}
                close={() => setView(null)}
              />
            )}
          </div>
        )}
      </div>
      {active.length === 0 && (
        <p className={`text-sm ${FLOATING_TEXT_SECONDARY}`}>
          No filters yet. Add one to narrow down the tasks.
        </p>
      )}
    </div>
  );
}
