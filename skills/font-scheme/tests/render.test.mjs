import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import { runInNewContext } from "node:vm";

const render = fileURLToPath(new URL("../scripts/render.sh", import.meta.url));
const script = readFileSync(
  new URL("../scripts/check-fonts.js", import.meta.url),
  "utf8",
);

test("every render uses and closes its own session, including on capture failure", (t) => {
  const dir = mkdtempSync(join(tmpdir(), "render-"));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const stub = (name, body) =>
    writeFileSync(join(dir, name), "#!/bin/sh\n" + body, { mode: 0o755 });
  stub("pgrep", 'printf "one\\ntwo\\n"');
  stub("magick", "exit 0");
  stub(
    "agent-browser",
    `
    echo "$*" >> calls
    [ "$1" = --session ] && [ "$3" = --config ] && [ -f "$4" ] || exit 9
    shift 4
    case "$*" in
      "eval --stdin") cat >/dev/null; echo "$VERIFIED" ;;
      "eval document.body.scrollHeight") echo 120 ;;
      "screenshot "*) exit "$CAPTURE" ;;
    esac
  `,
  );
  const sessions = new Set();
  for (const [capture, verified] of [
    [0, "true"],
    [0, "missing face"],
    [1, "true"],
  ]) {
    writeFileSync(join(dir, "calls"), "");
    const result = spawnSync("sh", [render, "test.html", "out.png"], {
      cwd: dir,
      encoding: "utf8",
      env: {
        ...process.env,
        PATH: dir + ":" + process.env.PATH,
        AGENT_BROWSER_SESSION: "unrelated",
        CAPTURE: String(capture),
        VERIFIED: verified,
      },
    });
    assert.equal(result.status, capture, result.stderr);
    assert.equal(
      result.stderr.includes("unverified fonts"),
      verified !== "true",
    );
    const calls = readFileSync(join(dir, "calls"), "utf8").trim().split("\n");
    const session = calls[0].split(" ")[1];
    assert.match(session, /^font-/);
    assert.ok(!sessions.has(session));
    sessions.add(session);
    for (const call of calls) {
      assert.ok(call.startsWith("--session " + session + " "));
      assert.ok(!call.includes("--all"));
    }
    assert.match(calls.at(-1), / close$/);
    assert.equal(calls.filter((line) => line.endsWith(" close")).length, 1);
  }
});

test("check visible text against the loaded family, weight range and style", async () => {
  const face = {
    family: "Probe",
    weight: "100 900",
    style: "normal",
    status: "loaded",
  };
  const check = (faces) =>
    runInNewContext(script, {
      NodeFilter: { SHOW_TEXT: 4 },
      getComputedStyle: () => ({
        visibility: "visible",
        fontFamily: '"Probe", sans-serif',
        fontWeight: "600",
        fontStyle: "normal",
      }),
      document: {
        createTreeWalker() {
          const nodes = [
            { data: "A字", parentElement: { getClientRects: () => [1] } },
          ];
          return { nextNode: () => nodes.shift() };
        },
        fonts: {
          status: "loaded",
          load: async (spec, text) => {
            assert.equal(spec, 'normal 600 16px "Probe"');
            assert.equal(text, "A字");
            if (!faces) throw Error("download failed");
            return faces;
          },
        },
      },
      setTimeout() {},
    });
  assert.equal(await check([face]), true);
  for (const faces of [
    null,
    [],
    [{ ...face, status: "error" }],
    [{ ...face, weight: "normal" }],
    [{ ...face, style: "italic" }],
    [{ ...face, family: "Other" }],
  ]) {
    assert.match(await check(faces), /Probe/);
  }
});
