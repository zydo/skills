import {it,expect} from "vitest";
import {execFile} from "node:child_process";
import {promisify} from "node:util";
import {readMigrationFiles} from "drizzle-orm/migrator";
import {pool} from "@/lib/db";
it("records the complete migration set exactly once across concurrent runs",async()=>{
 const run=()=>promisify(execFile)(process.execPath,["dist/migrate.mjs"]);
 await Promise.all([run(),run()]);
 const expected=readMigrationFiles({migrationsFolder:"drizzle"}).map(m=>m.hash);
 expect(expected.length).toBeGreaterThan(0);
 const actual=await pool.query("SELECT hash FROM drizzle.__drizzle_migrations ORDER BY id");
 expect(actual.rows.map(r=>r.hash)).toEqual(expected);
});
