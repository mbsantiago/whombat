import type { Meta, StoryObj } from "@storybook/nextjs-vite";

import PageLoading from "./PageLoading";

const meta: Meta<typeof PageLoading> = {
  title: "UI/PageLoading",
  component: PageLoading,
  parameters: { layout: "fullscreen" },
  decorators: [
    (Story) => (
      // Mimics the app shell: the loader centers in the space below the bar.
      <div className="flex flex-col min-h-screen">
        <div className="p-4 border-b">Navigation bar</div>
        <main className="flex flex-col grow">
          <Story />
        </main>
        <div className="p-4 border-t">Footer</div>
      </div>
    ),
  ],
};

export default meta;

type Story = StoryObj<typeof PageLoading>;

export const Default: Story = {};
