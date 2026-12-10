import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { useState } from "react";

import { DEFAULT_TASK_SORT, type TaskSort } from "@/lib/utils/taskSort";

import TaskSortMenu from "./TaskSortMenu";

const meta: Meta<typeof TaskSortMenu> = {
  title: "Annotation/TaskSortMenu",
  component: TaskSortMenu,
  render: (args) => {
    const [sort, setSort] = useState<TaskSort>(args.sort);
    return <TaskSortMenu sort={sort} onChange={setSort} />;
  },
};

export default meta;

type Story = StoryObj<typeof TaskSortMenu>;

export const Default: Story = { args: { sort: DEFAULT_TASK_SORT } };

export const Random: Story = {
  args: { sort: { key: "random", descending: false, seed: 12345 } },
};
