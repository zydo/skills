// R10/R7/R21: module boundaries enforced by ESLint in CI.

import { existsSync, readdirSync } from "node:fs";
import path from "node:path";

const modulesDir = path.resolve(import.meta.dirname, "src", "modules");
const modules = existsSync(modulesDir)
  ? readdirSync(modulesDir).filter(
      (d) => !d.startsWith("."),
    )
  : [];

/** For every module X, forbid importing any OTHER module's internal/. */
function crossModuleInternalRules() {
  return modules.flatMap((mod) => {
    const others = modules.filter((m) => m !== mod);
    return [
      {
        files: [`src/modules/${mod}/**`],
        rules: {
          "no-restricted-imports": [
            "error",
            {
              patterns: others.map((other) => ({
                group: [
                  `**/modules/${other}/internal/**`,
                  `@/modules/${other}/internal/**`,
                ],
                message: `Cross-module import of ${other}/internal is forbidden (R10); call ${other}'s service.ts instead.`,
              })),
            },
          ],
        },
      },
    ];
  });
}

import next from "eslint-config-next/core-web-vitals";
const config = [
  ...next, { ignores: ["dist/**","coverage/**","drizzle/**"] },
  {
    // R7/R10 acceptance: app/ never touches the database directly - it goes
    // through the owning module's service.ts.
    files: ["src/app/**"],
    rules: {
      "no-restricted-imports": [
        "error",
        {
          patterns: [
            {
              group: ["**/lib/db", "@/lib/db"],
              message:
                "src/app must not import lib/db (R7/R10); call the owning module's service.ts.",
            },
          ],
        },
      ],
    },
  },
  {
    // R10 rule 5: worker.ts registers module jobs only - never app/.
    files: ["src/worker*.ts"],
    rules: {
      "no-restricted-imports": [
        "error",
        {
          patterns: [
            {
              group: ["**/app/**", "@/app/**"],
              message: "worker.ts must not import app/ (R10).",
            },
          ],
        },
      ],
    },
  },
  ...crossModuleInternalRules(),
];
export default config;
