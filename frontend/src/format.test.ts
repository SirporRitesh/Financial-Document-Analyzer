import { describe, expect, it } from "vitest";
import { formatValue, formatYoy, priorValue } from "./format";

describe("formatValue", () => {
  it.each([
    [478834, "USD millions", "$478.8B"],
    [90, "USD millions", "$90M"],
    [-40, "USD millions", "-$40M"],
    [1200, "EUR millions", "€1.2B"],
    [8.98, "USD per share", "$8.98"],
    [12.34, "percent", "12.3%"],
    [5, "stores", "5 stores"],
  ])("%s %s", (value, unit, expected) => expect(formatValue(value, unit)).toBe(expected));
});

it("signs year-over-year changes", () => {
  expect(formatYoy(15.06)).toBe("+15.1%");
  expect(formatYoy(-30.8)).toBe("-30.8%");
  expect(formatYoy(0)).toBe("0.0%");
});

it("works the prior year back from the change", () => {
  expect(priorValue(1200, 20)).toBeCloseTo(1000);
  expect(priorValue(5, null)).toBeNull();
  // Undefined when the change is -100% or the sign flipped.
  expect(priorValue(5, -100)).toBeNull();
  expect(priorValue(-40, -140)).toBeNull();
});
