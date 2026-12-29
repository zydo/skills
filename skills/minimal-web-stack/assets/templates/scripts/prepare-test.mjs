import "./test-database.mjs";
import { promisify } from "node:util";
import { execFile } from "node:child_process";
const run = () => promisify(execFile)(process.execPath, ["dist/migrate.mjs"]);
await Promise.all([run(), run()]);
