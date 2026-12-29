import fs from "node:fs";
import path from "node:path";
import { parseArgs } from "node:util";
import pins from "../references/versions.json" with { type: "json" };

const { positionals, values: flags } = parseArgs({
  allowPositionals: true,
  options: {
    profile: { type: "string", default: "standard" },
    db: { type: "boolean" },
    jobs: { type: "boolean" },
    email: { type: "boolean" },
    region: { type: "string" },
  },
});
const { profile, region, email = false } = flags;
if (
  positionals.length !== 1 ||
  !["lite", "standard", "production"].includes(profile) ||
  (region && !/^[a-z]+(-[a-z]+)*$/.test(region))
)
  throw Error(
    "Usage: node scaffold.mjs NEW_DIRECTORY [--profile lite|standard|production] [--db] [--jobs] [--email] [--region REGION]",
  );
const jobs = !!flags.jobs || email,
  db = !!flags.db || jobs || profile !== "lite",
  sentry = profile !== "lite";
const features = { db, jobs, email, sentry };
const root = path.resolve(import.meta.dirname, "../assets/templates");
const out = path.resolve(positionals[0]);
fs.mkdirSync(out); // exclusive, never overwrite
const write = (name, data) => {
  const dest = path.join(out, name);
  fs.mkdirSync(path.dirname(dest), { recursive: true });
  fs.writeFileSync(dest, data);
};
function render(text) {
  const enabled = [true];
  const lines = text.split("\n").filter((line) => {
    const directive = line.match(/^(?:#|\/\/) (if (\w+)|endif)$/);
    if (!directive) return enabled.at(-1);
    const feature = directive[2];
    if (feature) {
      if (!(feature in features)) throw Error("Unknown flag " + feature);
      enabled.push(enabled.at(-1) && features[feature]);
    } else if (enabled.length > 1) enabled.pop();
    else throw Error("Extra endif");
    return false;
  });
  if (enabled.length !== 1) throw Error("Missing endif");
  return lines
    .join("\n")
    .replaceAll("{{PNPM_VERSION}}", pins.pnpm)
    .replaceAll("{{NODE_MAJOR}}", pins.node)
    .replaceAll("{{PG_MAJOR}}", pins.postgres)
    .replaceAll("{{ESBUILD_VERSION}}", pins.packages.esbuild);
}
for (const file of fs.readdirSync(root, { recursive: true })) {
  const name = file.split(path.sep).join("/");
  if (name === "docs/ops/launch.md" && profile !== "production") continue;
  const src = path.join(root, file);
  if (
    !fs.lstatSync(src).isFile() ||
    /^(MANIFEST.md|src\/lib\/llm.ts|test\/(server-action|stripe))/.test(name)
  )
    continue;
  if (
    !db &&
    /^(drizzle|docker-compose|scripts\/(migrate|bundle)|src\/(modules|lib\/(db|health))|test\/(cross-tenant|migrations)|docs\/ops)/.test(
      name,
    )
  )
    continue;
  if (
    !jobs &&
    /^(src\/(worker|lib\/(errors|queue)|modules\/_example\/jobs)|test\/jobs)/.test(
      name,
    )
  )
    continue;
  if (!email && /^(?:src\/(?:lib|modules)\/email|test\/email|drizzle\/(?:meta\/)?0001_)/.test(name)) continue;
  let data = render(fs.readFileSync(src, "utf8"));
  if (!email && name === "drizzle/meta/_journal.json") {
    const journal = JSON.parse(data);
    journal.entries = journal.entries.filter((m) => m.tag !== "0001_email_throttle");
    data = JSON.stringify(journal, null, 2);
  }
  if (name === "package.json") {
    const pkg = JSON.parse(data);
    pkg.minimalWebStack = { profile, ...features };
    const deps = ["next", "react", "react-dom", "zod", "server-only"];
    const dev = [
      "typescript",
      "vitest",
      "eslint",
      "eslint-config-next",
      "prettier",
      "@types/node",
      "@types/react",
      "@types/react-dom",
    ];
    if (sentry) deps.push("@sentry/nextjs");
    if (db) {
      deps.push("pg", "drizzle-orm");
      dev.push("@types/pg", "drizzle-kit", "esbuild");
      pkg.scripts.build += " && node scripts/bundle.mjs";
      pkg.scripts.migrate = "node scripts/bundle.mjs && node dist/migrate.mjs";
      pkg.scripts.test =
        "node scripts/bundle.mjs && node scripts/prepare-test.mjs && vitest run";
    }
    if (jobs) {
      deps.push("pg-boss", "pino");
      if (sentry) deps.push("@sentry/node");
      dev.push("tsx");
      pkg.scripts["dev:worker"] =
        "tsx watch --conditions=react-server src/worker.ts";
    }
    const resolve = (names) =>
      Object.fromEntries(
        names.sort().map((n) => [
          n,
          pins.packages[n] ??
            (() => {
              throw Error(n);
            })(),
        ]),
      );
    pkg.dependencies = resolve(deps);
    pkg.devDependencies = resolve(dev);
    data = JSON.stringify(pkg, null, 2) + "\n";
  }
  if (name === "render.yaml" && region)
    data = data
      .replaceAll(
        "    runtime: docker",
        "    runtime: docker\n    region: " + region,
      )
      .replace(
        "    plan: basic-1gb",
        "    region: " + region + "\n    plan: basic-1gb",
      );
  if (!db && name === "src/app/api/health/route.ts")
    data = "export async function GET(){return Response.json({ok:true});}\n";
  if (!db && ["scripts/prepare-test.mjs", "scripts/test-database.mjs"].includes(name)) continue;
  write(name, data);
}
write(".nvmrc", pins.node + "\n");
write("public/.gitkeep", "");
console.log("Created", out, { profile, ...features });
