import { defineConfig } from "vitest/config";

/**
 * Vitest configuration for the frontend.
 *
 * The foundation test suite is pure-logic (property tests over the shared
 * schema contracts), so the lightweight `node` environment is sufficient. A
 * DOM environment (jsdom) and Testing Library are added when component tests
 * arrive in later milestones.
 */
export default defineConfig({
  test: {
    environment: "node",
    include: ["tests/**/*.test.ts", "tests/**/*.test.tsx"],
  },
});
