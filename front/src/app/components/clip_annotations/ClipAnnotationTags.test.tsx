import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vite-plus/test";

import ClipAnnotationTags from "./ClipAnnotationTags";

describe("ClipAnnotationTags", () => {
  it("keeps the panel buttons on screen but inert while loading", () => {
    render(<ClipAnnotationTags />);

    const clear = screen.getByRole("button", { name: /clear tags/i });
    expect(clear.closest("[inert]")).not.toBeNull();
    expect(screen.getByRole("status")).toBeTruthy();
  });
});
