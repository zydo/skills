// Imported by the test runner and executed directly by the image smoke test.
const url = new URL(process.env.DATABASE_URL);
const project = process.env.COMPOSE_PROJECT_NAME;
const compose =
  import.meta.main &&
  process.argv[2] === "--smoke" &&
  project &&
  /^[a-z0-9][a-z0-9_-]*$/.test(project) &&
  process.env.SMOKE_NETWORK === project + "_default" &&
  url.hostname === "db";
const local = ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname);
if (
  !["postgres:", "postgresql:"].includes(url.protocol) ||
  !(local || compose) ||
  !/^\/[a-zA-Z0-9_-]+_test$/.test(url.pathname) ||
  url.search ||
  url.hash
) {
  throw Error("Use a separate local database named *_test with no URL options");
}
