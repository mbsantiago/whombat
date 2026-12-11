import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vite-plus/test";

import WhombatLoader from "./WhombatLoader";

function mockReducedMotion(reduce: boolean) {
  vi.stubGlobal(
    "matchMedia",
    vi.fn().mockImplementation((query: string) => ({
      matches: reduce && query.includes("reduce"),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    })),
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("WhombatLoader", () => {
  it("announces the loading state to screen readers", () => {
    mockReducedMotion(false);
    render(<WhombatLoader />);
    expect(screen.getByRole("status").textContent).toContain("Loading...");
  });

  it("moves the wave by default", () => {
    mockReducedMotion(false);
    const { container } = render(<WhombatLoader />);
    expect(container.querySelector("animate")).not.toBeNull();
  });

  it("keeps the wave still when the user prefers reduced motion", () => {
    mockReducedMotion(true);
    const { container } = render(<WhombatLoader />);
    expect(container.querySelector("path")).not.toBeNull();
    expect(container.querySelector("animate")).toBeNull();
  });

  it("uses the light bat in the dark theme", () => {
    mockReducedMotion(false);
    const { container } = render(<WhombatLoader theme="dark" />);
    const sources = [...container.querySelectorAll("img")].map((img) =>
      img.getAttribute("src"),
    );
    expect(sources).toEqual(["/whombat_no_wave_dark.svg"]);
  });
});
