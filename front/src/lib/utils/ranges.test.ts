import { describe, expect, it } from "vite-plus/test";

import { describeRange, lastDays } from "./ranges";

describe("describeRange", () => {
  it("returns null when nothing is set", () => {
    expect(describeRange(undefined)).toBeNull();
    expect(describeRange({})).toBeNull();
  });

  it("describes a lower bound alone", () => {
    expect(describeRange({ ge: "2024-10-01" }, { locale: "en-GB" })).toBe(
      "from 1 Oct 2024",
    );
  });

  it("describes an upper bound alone", () => {
    expect(describeRange({ le: "2024-10-31" }, { locale: "en-GB" })).toBe(
      "until 31 Oct 2024",
    );
  });

  it("describes both bounds", () => {
    expect(
      describeRange(
        { ge: "2024-10-01", le: "2024-10-31" },
        { locale: "en-GB" },
      ),
    ).toBe("1 Oct 2024 – 31 Oct 2024");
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
    expect(
      describeRange(
        { ge: "2024-10-31", le: "2024-10-01" },
        { locale: "en-GB" },
      ),
    ).toBe("31 Oct 2024 – 1 Oct 2024");
  });
});

describe("lastDays", () => {
  it("covers the days up to and including today", () => {
    expect(lastDays(7, new Date(2024, 9, 31))).toEqual({
      ge: "2024-10-24",
      le: "2024-10-31",
    });
  });

  it("crosses month and year boundaries", () => {
    expect(lastDays(30, new Date(2025, 0, 15))).toEqual({
      ge: "2024-12-16",
      le: "2025-01-15",
    });
  });
});
