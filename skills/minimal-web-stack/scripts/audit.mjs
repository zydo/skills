#!/usr/bin/env node
// audit.mjs — static checks for the minimal-web-stack rules.
// Usage: node audit.mjs REPO [--deep] [--json]
// Prints text or JSON; exits non-zero when there are errors.
//
// Rule-ID mapping for the render.yaml row (one file can trip several rules):
//   missing worker service -> R1 | preDeployCommand missing -> R2 |
//   worker without maxShutdownDelaySeconds -> R4 | ipAllowList 0.0.0.0/0 -> R11 |
//   autoDeployTrigger not checksPass -> R1 (release gating, §4.3)

import { readdirSync, readFileSync, lstatSync, existsSync } from "node:fs";
import path from "node:path";

import pins from "../references/versions.json" with { type: "json" };
import { isIPv4 } from "node:net";
const repo = process.argv.slice(2).find((x) => !x.startsWith("--"));
const json = process.argv.includes("--json");
const deep = process.argv.includes("--deep")
  ? await import("./deep.mjs")
  : null;
const manual = ["R7 session and authorization", "R6 rolling deploy"];
if (!repo || !existsSync(repo) || !lstatSync(repo).isDirectory()) {
  console.error("usage: node audit.mjs <repo>");
  process.exit(2);
}

const SKIP_DIRS = new Set([
  "node_modules",
  ".git",
  "dist",
  ".next",
  "build",
  "coverage",
  ".turbo",
  "out",
]);
const CODE_EXT = new Set([".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"]);

const findings = [];
const push = (rule, file, line, severity, doc, message) =>
  findings.push({
    rule,
    file: path.relative(repo, file),
    line,
    severity,
    doc,
    message,
  });

function* walk(dir) {
  for (const entry of readdirSync(dir)) {
    const p = path.join(dir, entry);
    let st;
    try {
      st = lstatSync(p);
    } catch {
      continue;
    }
    if (st.isDirectory()) {
      if (!SKIP_DIRS.has(entry)) yield* walk(p);
    } else if (st.isFile()) {
      yield p;
    }
  }
}

const lineOf = (text, idx) => text.slice(0, idx).split("\n").length;

/** Scan balanced parens starting at the "(" in text from startIdx. */
function parenSpan(text, startIdx) {
  let depth = 0;
  for (let i = startIdx; i < text.length; i++) {
    if (text[i] === "(") depth++;
    else if (text[i] === ")") {
      depth--;
      if (depth === 0) return i;
    }
  }
  return -1;
}

const files = [...walk(repo)];
const codeFiles = files.filter((f) => CODE_EXT.has(path.extname(f)));

// ---------------------------------------------------------------- package.json
const pkgPath = path.join(repo, "package.json");
let hasJobs = false,
  hasDb = false;
if (files.includes(pkgPath)) {
  let pkg = {};
  try {
    pkg = JSON.parse(readFileSync(pkgPath, "utf8"));
  } catch {
    push(
      "R12",
      pkgPath,
      1,
      "error",
      "references/deploy-render.md",
      "Invalid package.json",
    );
  }

  const all = { ...(pkg.dependencies ?? {}), ...(pkg.devDependencies ?? {}) };
  const bossVer = all["pg-boss"];
  // Existing projects can keep their original metadata until their next update.
  const features = pkg.minimalWebStack ?? pkg.minimalFullstack;
  hasJobs = !!bossVer || !!features?.jobs;
  hasDb = hasJobs || !!all.pg || !!features?.db;
  if (hasJobs) manual.push("R3 idempotency", "R4 drain", "R8 worker heartbeat");
  if (hasDb) manual.push("R5 live connections", "R9 restore drill");
  if (features?.email) manual.push("R13 deliverability");
  if (all.stripe) manual.push("R15 replay");
  if (features?.jobs && !bossVer)
    push("R2", pkgPath, 1, "error", "references/jobs.md", "Missing pg-boss");
  if (bossVer === undefined) {
    // queue layer missing entirely is a scaffold decision, not flagged here
  } else if (!/^\d+\.\d+\.\d+([-.+][\w.]+)?$/.test(bossVer)) {
    push(
      "R2",
      pkgPath,
      1,
      "error",
      "references/jobs.md",
      `pg-boss must be exact-pinned (got "${bossVer}"); minor upgrades migrate its own schema`,
    );
  }

  const pm = pkg.packageManager;
  const PNPM_MAJOR = pins.pnpm.split(".")[0];
  if (
    typeof pm !== "string" ||
    !/^pnpm@\d+\.\d+\.\d+(?:\+sha\d+\.[a-f0-9]+)?$/.test(pm) ||
    !pm.startsWith("pnpm@" + PNPM_MAJOR + ".")
  ) {
    push(
      "R12",
      pkgPath,
      1,
      "error",
      "references/deploy-render.md",
      `packageManager must pin pnpm exactly at major ${PNPM_MAJOR} (got ${JSON.stringify(pm ?? null)})`,
    );
  }

  // §7 dependencies without a matching ADR
  const GATED = [
    "ioredis",
    "redis",
    "bullmq",
    "kafkajs",
    "amqplib",
    "nats",
    "meilisearch",
    "typesense",
    "prisma",
  ];
  const GATED_PREFIX = [
    "@elastic/",
    "@opensearch-project/",
    "@pinecone-database/",
    "@qdrant/",
    "@zilliz/",
  ];
  const adrDir = path.join(repo, "docs", "adr");
  const adrText = existsSync(adrDir)
    ? files
        .filter(
          (f) =>
            f.startsWith(adrDir + path.sep) &&
            f.endsWith(".md") &&
            !f.includes("0000-template"),
        )
        .map((f) => readFileSync(f, "utf8").toLowerCase())
        .join("\n")
    : "";
  for (const dep of Object.keys(pkg.dependencies ?? {})) {
    const gated =
      GATED.includes(dep) || GATED_PREFIX.some((p) => dep.startsWith(p));
    if (!gated) continue;
    if (
      adrText
        .split(/^## decision\s*$/m)
        .slice(1)
        .some((section) =>
          section
            .split(/^## /m)[0]
            .split(/[^a-z0-9@/_-]+/)
            .includes(dep.toLowerCase()),
        )
    ) {
      manual.push("GATE confirm ADR for " + dep);
      continue;
    }
    push(
      "GATE",
      pkgPath,
      1,
      "error",
      "references/scaling-gate.md",
      `"${dep}" is on the not-adding list; ship docs/adr/ recording the §8 gate before adding it`,
    );
  }
}

// ---------------------------------------------------------------- next.config
const nextConfig = [
  "next.config.ts",
  "next.config.js",
  "next.config.mjs",
  "next.config.cts",
]
  .map((f) => path.join(repo, f))
  .find((f) => files.includes(f));
if (!nextConfig) {
  push(
    "R6",
    path.join(repo, "next.config.ts"),
    1,
    "error",
    "references/nextjs.md",
    "next.config not found; deploymentId (version-skew detection) is required (R6)",
  );
} else {
  const text = readFileSync(nextConfig, "utf8");
  if (!/deploymentId\s*:/.test(text)) {
    push(
      "R6",
      nextConfig,
      1,
      "error",
      "references/nextjs.md",
      "next.config is missing deploymentId (multi-instance version-skew detection)",
    );
  }
}

// ---------------------------------------------------------------- code scans
const MONEY_LIKE =
  /(price|amount|cost|total|balance|fee|revenue|cents|salary|subtotal|tax|discount|payment|refund)/i;
const SECRETISH =
  /(secret|token|password|apikey|api_key|private[-_]?key|credential)/i;

for (const file of codeFiles) {
  const rel = path.relative(repo, file).split(path.sep).join("/");
  let text;
  try {
    text = readFileSync(file, "utf8");
  } catch {
    continue;
  }

  if (deep)
    deep.inspect(rel, text, (pos, msg) =>
      push(
        "R10",
        file,
        lineOf(text, pos),
        "error",
        "references/code-structure.md",
        msg,
      ),
    );
  text = text.replace(/^[ \t]*\/\/.*$/gm, (m) => " ".repeat(m.length));
  // R6: edge runtime and cache directives that need a shared cacheHandler
  for (const re of [
    /runtime\s*[:=]\s*["']edge["']/,
    /export\s+const\s+revalidate\s*=/,
    /\bunstable_cache\s*\(/,
    /["']use\s+cache["']/,
  ]) {
    const m = text.match(re);
    if (m) {
      push(
        "R6",
        file,
        lineOf(text, m.index),
        "error",
        "references/nextjs.md",
        `"${m[0].trim()}" requires a shared cacheHandler/Edge setup this stack does not use (R6/§2)`,
      );
    }
  }

  // R7: secrets under NEXT_PUBLIC_ (Turnstile SITE keys are public by design)
  for (const m of text.matchAll(/NEXT_PUBLIC_[A-Z0-9_]+/g)) {
    const name = m[0];
    if (/TURNSTILE_SITE_KEY/i.test(name)) continue;
    if (SECRETISH.test(name)) {
      push(
        "R7",
        file,
        lineOf(text, m.index),
        "warn",
        "references/nextjs.md",
        `${name} looks like a secret; NEXT_PUBLIC_* is shipped to browsers`,
      );
    }
  }

  // R7/R10: src/app/** importing lib/db
  if (!deep && rel.startsWith("src/app/")) {
    for (const m of text.matchAll(/from\s+["']([^"']*lib\/db)["']/g)) {
      push(
        "R10",
        file,
        lineOf(text, m.index),
        "error",
        "references/code-structure.md",
        `src/app imports "${m[1]}" (R7/R10): call the owning module's service.ts instead`,
      );
    }
  }

  // R10: cross-module internal/ imports
  const modMatch = rel.match(/^src\/modules\/([^/]+)\//);
  if (!deep && modMatch) {
    const own = modMatch[1];
    for (const m of text.matchAll(
      /from\s+["'][^"']*modules\/([^/"']+)\/internal\//g,
    )) {
      if (m[1] !== own) {
        push(
          "R10",
          file,
          lineOf(text, m.index),
          "error",
          "references/code-structure.md",
          `module "${own}" imports modules/${m[1]}/internal (R10): use that module's service.ts`,
        );
      }
    }
  }

  // R19: timestamp( without withTimezone
  for (const m of text.matchAll(/\btimestamp\s*\(/g)) {
    const close = parenSpan(text, m.index + m[0].length - 1);
    const span = close === -1 ? "" : text.slice(m.index, close + 1);
    if (close !== -1 && !/withTimezone\s*:\s*true/.test(span)) {
      push(
        "R19",
        file,
        lineOf(text, m.index),
        "error",
        "references/postgres.md",
        "timestamp( without withTimezone: true (R19: timestamptz, UTC only)",
      );
    }
  }

  // R19: real/doublePrecision money columns
  for (const m of text.matchAll(/\b(real|doublePrecision)\s*\(/g)) {
    const lineStart = text.lastIndexOf("\n", m.index) + 1;
    const line = text.slice(lineStart, text.indexOf("\n", m.index));
    if (MONEY_LIKE.test(line)) {
      push(
        "R19",
        file,
        lineOf(text, m.index),
        "error",
        "references/postgres.md",
        `floating-point money column: ${m[1]}( with a money-like name (R19: bigint minor units)`,
      );
    }
  }

  // R3: schedule( given a db option
  for (const m of text.matchAll(/\.schedule\s*\(/g)) {
    const open = m.index + m[0].length - 1;
    const close = parenSpan(text, open);
    const span = close === -1 ? "" : text.slice(open, close + 1);
    if (/\bdb\s*:/.test(span)) {
      push(
        "R3",
        file,
        lineOf(text, m.index),
        "error",
        "references/jobs.md",
        "schedule() called with a db option (R3): cron schedules have no transaction",
      );
    }
  }
}

// ------------------------------------------------------- instrumentation worker
for (const name of [
  "instrumentation.ts",
  "instrumentation.js",
  "src/instrumentation.ts",
  "src/instrumentation.js",
]) {
  const f = path.join(repo, name);
  if (!files.includes(f)) continue;
  const text = readFileSync(f, "utf8");
  if (/new\s+PgBoss|boss\.work\s*\(|RUN_WORKER|startWorker/.test(text)) {
    push(
      "§3.4",
      f,
      1,
      "error",
      "references/jobs.md",
      "instrumentation.ts starts a worker: Next.js SIGTERM drains HTTP then exits, killing in-flight jobs (§3.4)",
    );
  }
}

// ---------------------------------------------------------------- render.yaml
const renderFiles = files.filter((f) => /(^|\/)render[^/]*\.ya?ml$/.test(f));
// Fast mode supports the block style produced by the generator. Use --deep
// for flow mappings, anchors, unusual indentation and quoted YAML keys.
function quick(text) {
  const lines = text.replace(/\s+#.*$/gm, "").replace(/^#.*$/gm, "");
  function blocks(key) {
    const section =
      lines.split(new RegExp("^" + key + ":", "m"))[1]?.split(/^\S/m)[0] ?? "";
    return section
      .split(/^ {2}- /m)
      .slice(1)
      .map((block) => {
        const fields = Object.fromEntries(
          [...block.matchAll(/^(?: {4})?(\w+):[ \t]*([^\n]*)/gm)].map(
            ([, k, v]) => [k, v.trim().replace(/^['"]|['"]$/g, "")],
          ),
        );
        if (fields.ipAllowList === "[]") fields.ipAllowList = [];
        else if (fields.ipAllowList === "")
          fields.ipAllowList = [
            ...block.matchAll(/- source:\s*['"]?([^\s'"]+)/g),
          ].map((m) => ({ source: m[1] }));
        return fields;
      });
  }
  return {
    services: blocks("services"),
    databases: blocks("databases"),
    envVarGroups: [
      {
        envVars: [
          {
            sync: /sync:\s*false/.test(
              lines.split(/^envVarGroups:/m)[1]?.split(/^\S/m)[0] ?? "",
            )
              ? false
              : true,
          },
        ],
      },
    ],
  };
}
if (!files.includes(pkgPath)) manual.push("Missing package.json");
if (!renderFiles.length) manual.push("No Render Blueprint found");
for (const f of renderFiles) {
  const text = readFileSync(f, "utf8");
  function fail(rule, message, pattern) {
    const index = text.search(pattern);
    push(
      rule,
      f,
      index < 0 ? 1 : lineOf(text, index),
      "error",
      rule === "R11" ? "references/postgres.md" : "references/deploy-render.md",
      message,
    );
  }
  try {
    const doc = deep ? deep.parseBlueprint(text) : quick(text);
    const services = doc.services ?? [];
    if (!services.some((s) => s.type === "web"))
      fail("R1", "Missing web service", /services:/);
    if (hasJobs && !services.some((s) => s.type === "worker"))
      fail("R1", "Jobs require a worker", /services:/);
    for (const s of services) {
      if (!["web", "worker"].includes(s.type)) continue;
      const at = new RegExp("type:\\s*" + s.type);
      if (s.autoDeployTrigger !== "checksPass")
        fail("R1", s.type + " needs autoDeployTrigger: checksPass", at);
      if (
        hasDb &&
        !/\bnode\s+dist\/migrate\.mjs\b/.test(s.preDeployCommand ?? "")
      )
        fail(
          "R2",
          s.type + " needs preDeployCommand: node dist/migrate.mjs",
          at,
        );
      if (s.type === "worker" && Number(s.maxShutdownDelaySeconds) !== 120)
        fail("R4", "Worker shutdown budget must be 120 seconds", at);
    }
    if (hasDb && !doc.databases?.length)
      manual.push("R11 verify external database access");
    for (const d of doc.databases ?? []) {
      const list = d.ipAllowList;
      if (
        !Array.isArray(list) ||
        list.length > 1 ||
        list.some(
          (e) => !isIPv4(e.source?.split("/")[0]) || !e.source.endsWith("/32"),
        )
      )
        fail(
          "R11",
          "Use [] or one approved /32 for database access",
          /ipAllowList:/,
        );
    }
    if (doc.envVarGroups?.some((g) => g.envVars?.some((e) => e.sync === false)))
      fail(
        "R1",
        "sync: false is invalid in environment groups",
        /envVarGroups:/,
      );
  } catch (e) {
    fail("R1", "Invalid Blueprint: " + e.message, /^/);
  }
}
const errors = findings.filter((f) => f.severity === "error").length;
const status = errors
  ? "FAIL"
  : findings.length
    ? "WARN"
    : !files.includes(pkgPath) || !renderFiles.length
      ? "UNKNOWN"
      : "PASS";
const result = {
  status,
  scope: deep ? "deep static" : "quick static",
  findings,
  unknown: manual,
};
if (json) console.log(JSON.stringify(result, null, 2));
else {
  for (const f of findings)
    console.log(
      f.severity === "error" ? "FAIL" : "WARN",
      f.rule,
      f.file + ":" + f.line,
      f.message,
      "(" + f.doc + ")",
    );
  console.log(
    status,
    result.scope,
    "checks:",
    errors,
    "errors,",
    findings.length - errors,
    "warnings",
  );
  for (const item of manual) console.log("UNKNOWN", item);
}
process.exitCode = errors ? 1 : 0;
