// No package code is executed. Registry tags are candidates, never automatic upgrades.
import pins from "../references/versions.json" with { type: "json" };
async function get(url) {
  const response = await fetch(url, { signal: AbortSignal.timeout(12000) });
  if (!response.ok) throw Error(String(response.status));
  return response.json();
}
const packages = { node: pins.node, pnpm: pins.pnpm, ...pins.packages };
const results = await Promise.all(
  Object.entries(packages).map(async ([name, pinned]) => {
    try {
      const latest =
        name === "node"
          ? (await get("https://nodejs.org/dist/index.json")).find((x) => x.lts)
              .version
          : (await get("https://registry.npmjs.org/" + name + "/latest"))
              .version;
      return {
        name,
        pinned,
        latest,
        status: (
          name === "node"
            ? latest.startsWith("v" + pinned + ".")
            : latest === pinned
        )
          ? "current"
          : "review",
      };
    } catch (e) {
      process.exitCode = 1;
      return { name, pinned, status: "unknown", error: e.message };
    }
  }),
);
console.table(results);
console.log(
  "Verify the Render Postgres major",
  pins.postgres,
  "against https://render.com/docs/postgresql-creating-connecting",
);
