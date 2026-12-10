import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { useState } from "react";

import { DEFAULT_TASK_SORT, type TaskSort } from "@/lib/utils/taskSort";

import SortButton from "./SortButton";

const meta: Meta<typeof SortButton> = {
  title: "Annotation/SortButton",
  component: SortButton,
  args: { sort: DEFAULT_TASK_SORT },
  render: (args) => {
    const [sort, setSort] = useState<TaskSort>(args.sort);
    return <SortButton sort={sort} onChange={setSort} />;
  },
};

export default meta;

type Story = StoryObj<typeof SortButton>;

export const Default: Story = {};
