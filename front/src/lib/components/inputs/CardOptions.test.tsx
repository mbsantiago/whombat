import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vite-plus/test";

import CardOptions from "./CardOptions";

const OPTIONS = [
  {
    value: "local",
    label: "Local",
    description: "Use a local folder.",
  },
  {
    value: "s3",
    label: "S3",
    description: "Use an S3-compatible bucket.",
  },
] as const;

describe("card options", () => {
  it("renders accessible radio cards and reports the selected value", () => {
    const onChange = vi.fn();
    render(
      <CardOptions
        legend="Storage backend"
        name="storage-type"
        options={OPTIONS}
        value="local"
        onChange={onChange}
        columns={2}
      />,
    );

    const localOption = screen.getByRole("radio", { name: /Local/ });
    expect((localOption as HTMLInputElement).checked).toBe(true);
    fireEvent.click(screen.getByRole("radio", { name: /S3/ }));

    expect(onChange).toHaveBeenCalledWith("s3");
  });
});
