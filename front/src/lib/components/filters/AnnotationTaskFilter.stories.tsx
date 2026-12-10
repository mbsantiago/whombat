import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { fn } from "storybook/test";

import AnnotationTaskFilter from "./AnnotationTaskFilter";

const meta: Meta<typeof AnnotationTaskFilter> = {
  title: "Filters/AnnotationTasks",
  component: AnnotationTaskFilter,
};

export default meta;

type Story = StoryObj<typeof AnnotationTaskFilter>;

export const Primary: Story = {
  args: {
    filter: {},
    onChangeField: fn(),
  },
};

export const WithActiveFilters: Story = {
  args: {
    filter: {
      recording_date: { ge: "2024-10-01", le: "2024-10-31" },
      recording_time: { ge: "22:00:00", le: "04:00:00" },
      search_recordings: "north",
    },
    onChangeField: fn(),
    onClearField: fn(),
    TagSearchBar: () => (
      <input
        aria-label="Search tags"
        placeholder="Search tags..."
        className="p-2.5 w-full text-sm rounded-sm border border-stone-300 bg-stone-200 dark:border-stone-600 dark:bg-stone-700"
      />
    ),
  },
};
