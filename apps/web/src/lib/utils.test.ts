import { describe, expect, it } from "vitest";

import { ApiError, fieldErrors } from "@/lib/api";
import {
  componentLabel,
  formatNumber,
  statusTone,
  titleCase,
  uniquify,
  unwrapCount,
  unwrapList,
} from "@/lib/utils";

describe("unwrapList", () => {
  it("returns an empty list for nullish data", () => {
    expect(unwrapList(null)).toEqual([]);
    expect(unwrapList(undefined)).toEqual([]);
  });

  it("returns plain arrays unchanged", () => {
    expect(unwrapList([1, 2, 3])).toEqual([1, 2, 3]);
  });

  it("extracts paginated results and tolerates a missing results field", () => {
    expect(unwrapList({ results: ["a"], count: 1 })).toEqual(["a"]);
    expect(unwrapList({} as { results?: string[] })).toEqual([]);
  });
});

describe("unwrapCount", () => {
  it("uses the envelope count when present", () => {
    expect(unwrapCount({ results: [1, 2], count: 9 })).toBe(9);
  });

  it("falls back to results length and zero", () => {
    expect(unwrapCount({ results: [1, 2] })).toBe(2);
    expect(unwrapCount(null)).toBe(0);
  });
});

describe("statusTone", () => {
  it("maps known statuses to visual tones", () => {
    expect(statusTone("critical")).toBe("red");
    expect(statusTone("pending_verification")).toBe("amber");
    expect(statusTone("verified")).toBe("green");
    expect(statusTone("scheduled")).toBe("blue");
    expect(statusTone("checked_in")).toBe("violet");
    expect(statusTone("unknown-status")).toBe("slate");
  });
});

describe("labels and formatting", () => {
  it("labels components and falls back to title case", () => {
    expect(componentLabel("rbc")).toBe("Red blood cells");
    expect(componentLabel("whole_blood")).toBe("Whole blood");
    expect(componentLabel("custom_component")).toBe("Custom Component");
  });

  it("formats numbers and missing values", () => {
    expect(formatNumber(null)).toBe("—");
    expect(formatNumber(1200)).toBe("1,200");
  });

  it("title-cases snake case values", () => {
    expect(titleCase("hospital_staff")).toBe("Hospital Staff");
    expect(titleCase("")).toBe("");
  });
});

describe("uniquify", () => {
  it("preserves order while removing duplicates", () => {
    expect(uniquify(["a", "b", "a", "c", "b"])).toEqual(["a", "b", "c"]);
  });
});

describe("fieldErrors", () => {
  it("extracts the first message per field", () => {
    const error = new ApiError(400, "validation_error", "Invalid input.", {
      email: ["Enter a valid email."],
      phone: "Too short.",
      ignored: [],
    });
    expect(fieldErrors(error)).toEqual({
      email: "Enter a valid email.",
      phone: "Too short.",
    });
  });

  it("returns an empty object for unrelated errors", () => {
    expect(fieldErrors(new Error("boom"))).toEqual({});
  });
});
