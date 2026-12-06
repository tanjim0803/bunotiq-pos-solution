import { defineConfig } from "vitest/config";
import path from "node:path";

/**
 * The test configuration.
 *
 * The offline tests need a browser-like environment: IndexedDB (faked),
 * `crypto.subtle`, `TextEncoder` and `structuredClone`. `jsdom` plus
 * `fake-indexeddb` provide them.
 */
export default defineConfig({
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./tests/setup.ts"],
    include: ["tests/**/*.test.ts", "tests/**/*.test.tsx"],
    globals: true,
  },
});
