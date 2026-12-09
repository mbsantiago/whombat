import type { Meta, StoryObj } from "@storybook/nextjs-vite";

import type { AnnotationTask } from "@/lib/types";

import GoToMenu from "./GoToMenu";

const meta: Meta<typeof GoToMenu> = {
  title: "Annotation/GoToMenu",
  component: GoToMenu,
};

export default meta;

type Story = StoryObj<typeof GoToMenu>;

const task = {
  uuid: "00000000-0000-4000-8000-000000000001",
  status_badges: [],
  created_on: new Date(),
} as AnnotationTask;

export const Found: Story = {
  args: {
    lookup: async () => task,
    onFound: () => {},
  },
};

export const NotFound: Story = {
  args: {
    lookup: async () => {
      const { AxiosError } = await import("axios");
      throw new AxiosError("Not found", "ERR", undefined, undefined, {
        status: 404,
      } as never);
    },
    onFound: () => {},
  },
};
