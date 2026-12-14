import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import os from "node:os";
import { spawnSync } from "node:child_process";
import { parse } from "yaml";
import pins from "../../references/versions.json" with { type: "json" };
const root = path.resolve(import.meta.dirname, "..");
function run(script, ...args) {
  return spawnSync(
    process.execPath,
    [path.join(root, script + ".mjs"), ...args],
    { encoding: "utf8" },
  );
}
function project(t, ...args) {
  const parent = fs.mkdtempSync(path.join(os.tmpdir(), "mws-test-"));
  t.after(() => fs.rmSync(parent, { recursive: true, force: true }));
  const dir = path.join(parent, "app");
  const result = run("scaffold", dir, ...args);
  assert.equal(result.status, 0, result.stderr);
  return dir;
}
function audit(dir, deep = false) {
  const r = run("audit", dir, "--json", ...(deep ? ["--deep"] : []));
  assert.ok(r.stdout, r.stderr);
  const data = JSON.parse(r.stdout);
  assert.equal(r.status, data.status === "FAIL" ? 1 : 0);
  return data;
}
for (const [profile, flags, db, jobs, email] of [
  ["lite", [], false, false, false],
  ["lite", ["--db"], true, false, false],
  ["lite", ["--jobs"], true, true, false],
  ["standard", [], true, false, false],
  ["production", ["--email"], true, true, true],
]) {
  test([profile, ...flags].join(" "), (t) => {
    const dir = project(t, "--profile", profile, ...flags);
    const read = (name) => fs.readFileSync(path.join(dir, name), "utf8");
    const pkg = JSON.parse(read("package.json"));
    const blueprint = parse(read("render.yaml"));
    assert.deepEqual(pkg.minimalWebStack, {
      profile, db, jobs, email, sentry: profile !== "lite",
    });
    assert.equal(pkg.packageManager, "pnpm@" + pins.pnpm);
    assert.equal(!!blueprint.databases, db);
    assert.equal(
      blueprint.services.some((s) => s.type === "worker"),
      jobs,
    );
    assert.equal(!!pkg.dependencies["pg-boss"], jobs);
    assert.equal(
      fs.existsSync(path.join(dir, "docs/ops/launch.md")),
      profile === "production",
    );
    assert.equal(read("scripts/smoke.sh").includes("RESEND_API_KEY"), email);
    assert.equal(
      !!pkg.dependencies["@sentry/node"],
      jobs && profile !== "lite",
    );
    assert.equal(
      !!parse(read(".github/workflows/ci.yml")).jobs.check.services,
      db,
    );
    for (const f of fs.readdirSync(dir, { recursive: true })) {
      if (fs.statSync(path.join(dir, f)).isFile())
        assert.doesNotMatch(
          read(f),
          /\{\{[A-Z_]+\}\}|^(?:#|\/\/) (?:if |endif)/m,
        );
    }
    for (const deep of [false, true]) {
      const report = audit(dir, deep);
      assert.equal(report.status, "PASS", JSON.stringify(report.findings));
      assert.ok(report.unknown.length);
    }
    assert.notEqual(run("scaffold", dir).status, 0);
  });
}
test("Blueprint comments, missing gates, wrong shutdown and public access", (t) => {
  const dir = project(t, "--jobs");
  const file = path.join(dir, "render.yaml");
  const text = fs.readFileSync(file, "utf8") + "\n# Never open 0.0.0.0/0\n";
  fs.writeFileSync(file, text);
  for (const deep of [false, true])
    assert.equal(audit(dir, deep).status, "PASS");
  fs.writeFileSync(
    file,
    text
      .replaceAll("autoDeployTrigger: checksPass", "")
      .replace("Seconds: 120", "Seconds: 1")
      .replace("ipAllowList: []", "ipAllowList:\n      - source: 0.0.0.0/0"),
  );
  for (const deep of [false, true])
    assert.deepEqual(
      new Set(audit(dir, deep).findings.map((f) => f.rule)),
      new Set(["R1", "R4", "R11"]),
    );
});
test("deep checks resolve relative dynamic imports and inline YAML", (t) => {
  const dir = project(t);
  fs.writeFileSync(
    path.join(dir, "src/app/example.ts"),
    "export const load=()=>import('../lib/db.js')",
  );
  fs.appendFileSync(
    path.join(dir, "render.yaml"),
    "envVarGroups: [{name: sample, envVars: [{key: SAMPLE, sync: false}]}]\n",
  );
  const report = audit(dir, true);
  for (const rule of ["R1", "R10"])
    assert.ok(report.findings.some((f) => f.rule === rule));
});
test("review known projects", () => {
  const fixture = (name) => path.join(import.meta.dirname, "fixtures", name);
  for (const deep of [false, true]) {
    assert.equal(audit(fixture("compliant"), deep).status, "PASS");
    const report = audit(fixture("violations"), deep);
    for (const rule of [
      "R1",
      "R2",
      "R3",
      "R4",
      "R6",
      "R7",
      "R10",
      "R11",
      "R12",
      "R19",
      "GATE",
    ])
      assert.ok(
        report.findings.some((f) => f.rule === rule),
        rule,
      );
  }
});

test("audit recognizes projects created before the rename", (t) => {
  const dir = project(t, "--email");
  const file = path.join(dir, "package.json");
  const pkg = JSON.parse(fs.readFileSync(file, "utf8"));
  pkg.minimalFullstack = pkg.minimalWebStack;
  delete pkg.minimalWebStack;
  fs.writeFileSync(file, JSON.stringify(pkg));
  assert.ok(audit(dir).unknown.includes("R13 deliverability"));
});
