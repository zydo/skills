import { build } from "esbuild";

// R1: worker.mjs and migrate.mjs are esbuild bundles in the final image.
//   --bundle --platform=node --format=esm --external:pg-native
// plus a createRequire banner (CJS dynamic require inside an ESM bundle)
// and the react-server condition so `import "server-only"` resolves to the
// same empty module it gets in the Next.js server build (services and jobs
// share code with the worker).

const banner = {
  js: "import { createRequire as createBundleRequire } from 'node:module'; const require = createBundleRequire(import.meta.url);",
};

const common = {
  bundle: true,
  platform: "node",
  format: "esm",
  // pg-native is loaded by pg only when native bindings are requested - it is
  // never imported, so keeping it external avoids a bundling error. Everything
  // else (Sentry included) is bundled: the runtime stage has no node_modules.
  external: ["pg-native"],
  banner,
  conditions: ["react-server"],
  sourcemap: true,
  logLevel: "info",
};

// if jobs
await build({
  ...common,
  entryPoints: ["src/worker.ts"],
  outfile: "dist/worker.mjs",
});

// endif
await build({
  ...common,
  entryPoints: ["scripts/migrate.ts"],
  outfile: "dist/migrate.mjs",
});
