import { describe, expect, it } from "vitest";
import { formatBigCount } from "./utils";

describe("formatBigCount", () => {
  it("formats small integer counts using the Vietnamese locale", () => {
    expect(formatBigCount("12345")).toBe("12.345");
  });

  it("shortens very large counts without converting them to an unsafe number", () => {
    expect(formatBigCount("12345678901234567890")).toBe(
      "12345…7890 (20 chữ số)",
    );
  });

  it("leaves non-integer text unchanged", () => {
    expect(formatBigCount("not a count")).toBe("not a count");
  });
});
