/**
 * Toolchain smoke test for the frontend.
 *
 * Verifies that:
 * - Vitest collects and runs the suite,
 * - fast-check executes a property with >=100 iterations,
 * - the shared schema mirror imports cleanly into the frontend.
 *
 * Requirement 20.1 (dashboard renders the Security_Score) relies on these
 * shared severity/score contracts being correct and consistent.
 */

import fc from "fast-check";
import { describe, expect, it } from "vitest";

import { SEVERITY_RANK, Severity } from "../lib/schemas";

describe("shared schema contracts (frontend mirror)", () => {
  it("every severity exposes a rank within the inclusive range 0..4", () => {
    let iterations = 0;
    fc.assert(
      fc.property(fc.constantFrom(...Object.values(Severity)), (severity) => {
        iterations += 1;
        const rank = SEVERITY_RANK[severity];
        return rank >= 0 && rank <= 4;
      }),
      { numRuns: 100 },
    );
    // Confirm the property genuinely ran the configured >=100 iterations.
    expect(iterations).toBe(100);
  });

  it("ranks strictly order Critical above Informational", () => {
    expect(SEVERITY_RANK[Severity.Critical]).toBeGreaterThan(
      SEVERITY_RANK[Severity.Informational],
    );
  });
});
