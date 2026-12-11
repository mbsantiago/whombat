import { describe, expect, it } from "vite-plus/test";

import { DEFAULT_TASK_SORT, newSeed, toSortBy } from "./taskSort";

describe("toSortBy", () => {
  it("prefixes a descending order with a dash", () => {
    expect(toSortBy({ key: "completed_on", descending: true, seed: 0 })).toBe(
      "-completed_on",
    );
  });

  it("leaves an ascending order as is", () => {
    expect(
      toSortBy({ key: "recording_date", descending: false, seed: 0 }),
    ).toBe("recording_date");
  });

  it("ignores the direction of a random order", () => {
    expect(toSortBy({ key: "random", descending: true, seed: 5 })).toBe(
      "random",
    );
  });

  it("sorts by newest first by default", () => {
    expect(toSortBy(DEFAULT_TASK_SORT)).toBe("-created_on");
  });
});

describe("newSeed", () => {
  it("returns a non-negative integer", () => {
    const seed = newSeed();
    expect(Number.isInteger(seed)).toBe(true);
    expect(seed).toBeGreaterThanOrEqual(0);
  });
});
