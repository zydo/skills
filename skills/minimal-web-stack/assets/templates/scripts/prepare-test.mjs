import {promisify} from "node:util";
import {execFile} from "node:child_process";
const url=new URL(process.env.DATABASE_URL);
if(!["localhost","127.0.0.1","[::1]"].includes(url.hostname)||!url.pathname.endsWith("_test")||url.search)throw Error("Use a separate local database named *_test with no URL options");
const run=()=>promisify(execFile)(process.execPath,["dist/migrate.mjs"]);
await Promise.all([run(),run()]);
