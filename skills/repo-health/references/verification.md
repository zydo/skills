# Verification

How to prove a fix works and the tree is clean. Organized by concern; the
per-ecosystem commands are examples, not requirements. Always prefer the
commands the project itself documents (Makefile, task runner, CI workflow).

## 1. Baseline first

Run the checks selected for this scope once before any change and save the output (scratch
location, never committed). Later runs are compared to it: the sweep must
add no new failures, and must say which pre-existing failures it fixed or
left alone.

Find the commands in this order: project docs and agent instruction files,
the CI workflow (it is the ground truth of what must pass), task runners
(`Makefile`, `justfile`, `package.json` scripts, `tox.ini`/`noxfile.py`).

Baseline pitfalls:
- **Pinned toolchains.** Resolve the repository's pinned toolchain before
  running checks: warnings introduced by a newer system compiler are not
  proof that the pinned build is broken. A gate that compares files with
  formatter output, when the formatter is missing and the tool degrades
  "tolerantly", reports every file of that language as stale; count such
  failures by file type and treat a whole-language block as setup needed,
  then look at the remaining per-file failures.
- **Harness environment.** If a baseline harness fails, reproduce its
  environment before treating it as a finding (ports, proxies, resident
  daemons). A fixed local port another service holds is the classic false
  alarm; the harness should bind a free one.
- **Tools that write.** Hook runners (pre-commit, lint-staged) and `--fix`
  linters rewrite files even when you only meant to check. Compare
  `git status` before and after the baseline, and record what they changed
  as a finding instead of passing it off as your own edit.
- **Not runnable here.** Tests that need hardware or an OS this machine
  lacks (GPU, another platform) are "not runnable here", not pre-existing
  failures: run the subset you can and name the rest in the report.
- **Container or VM inputs.** Before container or VM tests, inspect the
  input mounts: use a tracked-source archive or explicit allowlist, not a
  whole checkout that contains ignored credentials. Read-only mounts
  prevent writes, not reads; host UID/mode mapping is not a sufficient
  confidentiality boundary. Verify secret directories and real user
  configuration are absent without reading their contents.

## 2. Regression proof (stash-revert)

A regression test is only trusted after it has been seen failing without
the fix:

1. Fix and test are in the working tree; the test passes.
2. Revert only the fix, keeping the test. For example:
   `git stash push -- <fixed source files>` (not the test file), or
   `git diff <fixed files> > <scratch>/fix.patch && git checkout -- <fixed files>`.
3. Run the test: it must fail, for the expected reason (read the assertion
   message, not just the exit code). If it fails earlier on an unrelated
   precondition (an uninitialized global, a missing service), stub that
   precondition in the test so the unfixed run reaches the code under test.
4. Restore the fix (`git stash pop` / `git apply fix.patch`) and re-run: it
   passes.

If the test passes without the fix, it does not test the fix. Rewrite it.

For build scripts and task runners, prove behaviour with stub binaries
(`docker`, `uv`, ...) on `PATH` that log their arguments and environment,
not with a dry run: `make -n` still executes recipe lines that contain
`$(MAKE)`, so it can launch a whole test suite. To re-check the unfixed
state without stashing a dirty tree, export it instead:
`git archive HEAD <paths> | tar -x -C <scratch>`.

When the project's contribution rules forbid adding tests, run the same
stash-revert proof with a probe script kept in the scratch location (driving
the real app, e.g. an in-process test client), and record the probe and both
outcomes in the commit or PR description instead of committing a test. If
the project has no runnable environment, build one in the scratch location
from its lockfile with an interpreter inside the declared version range.

## 3. Service-backed tests

For a full sweep or findings that require service-backed tests, include
those tests in the suite. Do not skip them as "integration only":
- Start the services locally the way the project documents (compose file,
  dev container, test fixtures that spawn a service).
- Confirm the tests actually ran (not skipped by a missing-service guard):
  check the skip count in the runner output.
- Stop what you started when done, unless it was already running.

## 4. Smoke-run touched entry points

Unit tests do not prove a CLI, server or worker still starts and does its
job. For each touched entry point:
- Run `--help` and a representative real invocation against real or
  representative data (a sample dataset, a local copy, a dry-run mode).
- For servers: start, hit the touched routes (including the rejection paths
  of hardening fixes), check status codes and headers, stop.
- Never point a smoke run at production data or services with write access
  unless the user said so.

## 5. Deployment and config validation

- Validate manifests with the tool itself: e.g. `docker compose config`,
  `kubectl apply --dry-run=client`, `terraform validate`, `helm template`,
  `actionlint` for CI workflows.
- Validate with each supported tool version, especially the documented
  minimum: newer versions accept syntax that older ones reject. If the
  minimum version is not installed, run it in a container or say in the
  report that it was not checked.
- Validate sample/example configs against the settings schema.

## 6. Lint, format, types

- Lint and formatter in **check** mode on the whole repo, not just the
  changed files (a moved file can break an import elsewhere).
- When passing a file list to a hook runner, pipe it through `xargs`: zsh
  does not word-split an unquoted `$FILES`, so every hook sees one bogus
  name and reports "no files to check", which reads like a pass. A hook
  that skipped is not a hook that passed.
- Type checker if the project has one.
- Never add ignores, `noqa`, `type: ignore`, or loosen config to get green.
  If a rule is wrong for a line, that is a decision for the user.

## 7. Adversarial diff review

Re-read `git diff` (and later the commits) as CI, a reviewer and an
attacker would:
- Every reference to a renamed or moved symbol updated? Grep the old name.
- After a scripted bulk edit, tally the changed lines by content
  (`git diff -U0 | grep '^[-+] ' | sort | uniq -c`); every removed or added
  line must belong to an intended mapping. Collateral edits hide in large
  mechanical diffs.
- Docs in every language updated?
- Stray debug output, scratch files, local config, secrets, generated caches?
- Does any fix change user-visible behaviour that needs the user's decision?

## 8. CI after push

- Watch the run for the pushed commit (e.g. `gh run watch`, `gh run list
  --commit <sha>`, or the CI provider's CLI).
- On failure, read the failing job's log (e.g. `gh run view <id> --log-failed`)
  and diagnose against the base revision and an equivalent environment.
  Do not change unrelated code or checks to repair a failure the PR did not
  cause unless the user authorized that scope. Check actionable review
  follow-ups on the PR being worked on too.
  Do not re-run blindly; re-run only for a demonstrated flake,
  and say so in the report.
- Re-check after a specific fix. Report persistent blockers.

## Per-ecosystem hints (examples only)

| Concern | Python | JS/TS | Go | Rust | JVM |
|---|---|---|---|---|---|
| Lint | `ruff check` | `eslint` | `go vet`, `staticcheck` | `cargo clippy` | `gradle check` |
| Format check | `ruff format --check` | `prettier --check` | `gofmt -l` | `cargo fmt --check` | `spotlessCheck` |
| Types | `mypy`, `pyright` | `tsc --noEmit` | (compiler) | (compiler) | (compiler) |
| Dead code | `vulture` | `knip`, `ts-prune` | `deadcode`, `staticcheck -checks U1000` | compiler warnings | IDE inspections |
| Unused deps | `deptry` | `knip` | `go mod tidy -diff` | `cargo machete` | `mvn dependency:analyze` |
| Vulnerabilities | `pip-audit` | `npm audit` | `govulncheck` | `cargo audit` | `osv-scanner` |
| Tests | `pytest` | `vitest`, `jest` | `go test ./...` | `cargo test` | `gradle test` |
