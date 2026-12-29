import { defineConfig } from "vitest/config";

// Tests run against a REAL Postgres (§13): the docker-compose pgvector
// container locally, the pgvector service container in CI. No pg mocks.
export default defineConfig({
  test: {
    environment: "node",
// if db
    setupFiles: ["./scripts/test-database.mjs"],
// endif
    fileParallelism: false, // tests share one database; keep runs serial
    testTimeout: 30_000,
  },
  resolve: {
    alias: {
      // service.ts carries `import "server-only"` (R7); outside the Next.js
      // build it must resolve to the same empty module.
      "server-only": new URL("./scripts/empty-stub.js", import.meta.url)
        .pathname,
      "@": new URL("./src/", import.meta.url).pathname,
    },
  },
});
