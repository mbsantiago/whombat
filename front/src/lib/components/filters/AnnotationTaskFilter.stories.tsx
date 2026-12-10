import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { useState } from "react";

import type { AnnotationTaskFilter as Filter } from "@/lib/types";

import AnnotationTaskFilter from "./AnnotationTaskFilter";
import FilterButton from "./FilterButton";

const TagSearchBar = ({
  onSelectTag,
}: {
  onSelectTag: (tag: { key: string; value: string }) => void;
}) => (
  <div className="flex flex-col gap-1">
    <input
      aria-label="Search tags"
      placeholder="Search tags..."
      className="p-2.5 w-full text-sm rounded-sm border border-stone-300 bg-stone-200 dark:border-stone-600 dark:bg-stone-700"
    />
    {["species: owl", "sound: weird sound", "quality: noisy"].map((text) => (
      <button
        key={text}
        type="button"
        className="py-1 px-2 text-sm text-left rounded-sm hover:bg-stone-200"
        onClick={() => {
          const [key, value] = text.split(": ");
          onSelectTag({ key, value });
        }}
      >
        {text}
      </button>
    ))}
  </div>
);

const meta: Meta<typeof AnnotationTaskFilter> = {
  title: "Filters/AnnotationTasks",
  component: AnnotationTaskFilter,
  render: (args) => {
    const [filter, setFilter] = useState<Filter>(args.filter);
    return (
      <div className="p-4 min-h-[420px]">
        <AnnotationTaskFilter
          {...args}
          filter={filter}
          TagSearchBar={TagSearchBar as any}
          onChangeField={(key, value) =>
            setFilter((prev) => ({ ...prev, [key]: value }))
          }
          onClearField={(key) =>
            setFilter((prev) => {
              const next = { ...prev };
              delete next[key];
              return next;
            })
          }
        />
      </div>
    );
  },
};

export default meta;

type Story = StoryObj<typeof AnnotationTaskFilter>;

export const Empty: Story = {
  args: { filter: {} },
};

export const WithActiveFilters: Story = {
  args: {
    filter: {
      completed: false,
      rejected: true,
      clip_annotation_tag: { key: "sound", value: "weird sound" },
      recording_date: { ge: "2024-10-01", le: "2024-10-31" },
      recording_time: { ge: "22:00:00", le: "04:00:00" },
      search_recordings: "north",
    },
  },
};

export const InsideTheFilterDialog: Story = {
  args: {
    filter: { clip_annotation_tag: { key: "sound", value: "weird sound" } },
  },
  render: (args) => {
    const [filter, setFilter] = useState<Filter>(args.filter);
    return (
      <FilterButton title="Filter Tasks" count={Object.keys(filter).length}>
        {() => (
          <AnnotationTaskFilter
            {...args}
            filter={filter}
            TagSearchBar={TagSearchBar as any}
            onChangeField={(key, value) =>
              setFilter((prev) => ({ ...prev, [key]: value }))
            }
            onClearField={(key) =>
              setFilter((prev) => {
                const next = { ...prev };
                delete next[key];
                return next;
              })
            }
          />
        )}
      </FilterButton>
    );
  },
};
