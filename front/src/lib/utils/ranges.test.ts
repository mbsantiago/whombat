import { describe, expect, it } from "vite-plus/test";

import { describeRange } from "./ranges";

describe("describeRange", () => {
  it("returns null when nothing is set", () => {
    expect(describeRange(undefined)).toBeNull();
    expect(describeRange({})).toBeNull();
  });

  it("describes a lower bound alone", () => {
    expect(describeRange({ ge: "2024-10-01" })).toBe("from 2024-10-01");
  });

  it("describes an upper bound alone", () => {
    expect(describeRange({ le: "2024-10-31" })).toBe("until 2024-10-31");
  });

  it("describes both bounds", () => {
    expect(describeRange({ ge: "2024-10-01", le: "2024-10-31" })).toBe(
      "2024-10-01 – 2024-10-31",
    );
  });

  it("drops zero seconds from times", () => {
    expect(
      describeRange({ ge: "06:00:00", le: "18:30:15" }, { time: true }),
    ).toBe("06:00 – 18:30:15");
  });

  it("flags a time range that wraps past midnight", () => {
    expect(
      describeRange({ ge: "22:00:00", le: "04:00:00" }, { time: true }),
    ).toBe("22:00 – 04:00 (past midnight)");
  });

  it("does not flag a date range that is written backwards", () => {
    expect(describeRange({ ge: "2024-10-31", le: "2024-10-01" })).toBe(
      "2024-10-31 – 2024-10-01",
    );
  });
});
