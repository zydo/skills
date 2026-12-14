import { defineConfig } from "drizzle-kit";

// Dev-only: drizzle-kit generates SQL into ./drizzle and is NOT installed in
// the production image (R1). Production runs dist/migrate.mjs (R2).
export default defineConfig({
  schema: "./src/modules/*/schema.ts",
  out: "./drizzle",
  dialect: "postgresql",
  dbCredentials: {
    url: process.env.DATABASE_URL!,
  },
});
