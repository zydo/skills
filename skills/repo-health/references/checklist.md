# Finding checklist

Generic catalog of problem patterns. Each entry: **Pattern → Why it matters →
How to detect → Fix**. Entries are project-agnostic. Cap: 60 entries. Cite
the entry ID (E3, C13, ...) with every finding; a finding no entry covers is
`new` and a candidate entry for this file.

---

## Exposure and hardening

### E1. Path parameter forwarded into an upstream URL
- **Why:** a proxy that interpolates a user-supplied path segment into a
  backend URL can be steered to other backend endpoints. HTTP clients
  normalize `..` and `%2E%2E` dot segments, so URL-encoding alone does not
  stop it.
- **Detect:** catch-all or path parameters used to build outbound URLs
  (f-strings, template strings, `urljoin`, string concatenation with a base
  URL). Try `../`, `%2e%2e/`, `%2F` and absolute URLs as input.
- **Fix:** validate against a canonical form (strict allowlist regex or an
  ID type) before building the URL; reject with 404 and make no upstream call.
  Add a test that asserts the upstream is never hit.

### E2. API docs, schemas or debug routes exposed by a default mode
- **Why:** interactive docs and schema JSON map the whole API surface for an
  attacker; debug routes registered only in a "dev" mode often skip auth.
  When the mode defaults to dev and only one install path (e.g. the container
  image) sets production, every other documented install path ships them.
- **Detect:** framework defaults that auto-mount docs/schema routes; request
  the usual paths (`/docs`, `/redoc`, `/openapi.json`, `/swagger*`) on the
  public app. Grep for routes registered under a mode check
  (`if ENV == 'dev'`), find the mode's default, and list which install paths
  (container, package CLI, start scripts) override it.
- **Fix:** put an auth dependency on debug routes regardless of mode;
  changing the mode default is user-visible, so report it for a decision.

### E3. Unbounded request bodies
- **Why:** reading the full body into memory before validation allows
  memory exhaustion with one request.
- **Detect:** handlers that read the whole body (`await request.body()`,
  `req.read()`, `io.ReadAll`) or accept free-form strings without a length cap.
  A router's limit may protect only its standard extractors: trace raw-body
  handlers separately. Check compressed inputs against a decompressed-output
  budget, including stacked encodings; a compressed-byte limit alone is not
  enough.
- **Fix:** cap by declared `Content-Length` and while streaming (a lying or
  missing header must not bypass it); answer 413. Cap field lengths in the
  schema too.

### E4. Exception text sent to clients
- **Why:** string-formatting an exception into a response or stream event
  leaks internal hosts, ports, SQL and third-party provider messages.
- **Detect:** `str(e)`, `f"{e}"`, `repr(e)`, `err.message`, `err.Error()`
  inside response bodies, error events or status fields that clients read.
- **Fix:** log the details server-side; return a fixed message (optionally
  with a correlation ID).

### E5. Missing anti-framing and other baseline headers
- **Why:** without them, pages can be framed (clickjacking), forms
  re-targeted, base URLs hijacked, content-type sniffed.
- **Detect:** inspect response headers of HTML routes: CSP
  `frame-ancestors` plus legacy `X-Frame-Options`, `form-action`,
  `base-uri`, `object-src`, `X-Content-Type-Options: nosniff`.
- **Fix:** set them in one middleware or at the edge proxy; test for them.

### E6. Unbounded external calls while holding a lock or scheduler slot
- **Why:** one hung subprocess or network call blocks every later run that
  waits on the same lock or slot.
- **Detect:** subprocess calls and network clients without a timeout inside
  locked sections, cron/scheduler jobs, or single-worker queues.
- **Fix:** explicit timeouts on every such call; release the lock on timeout;
  log it as a failed run.

### E7. Internal health or admin endpoints reachable through a public proxy
- **Why:** a proxy meant to expose one backend route often forwards more.
- **Detect:** for each proxy, enumerate what upstream paths it *can* reach,
  not what it is meant to reach; probe admin/health/metrics paths through it.
- **Fix:** allowlist the forwarded paths; keep internal endpoints off the
  public network.

### E8. Security-posture classifier more literal than the platform's resolver
- **Why:** two consumers of the same user-supplied string normalize it
  differently — the platform (DNS, filesystem, URL parser) resolves a spelling
  variant to the sensitive class while the classifier does not — so a variant
  spelling silently takes the unsafe branch. A typo must be able to narrow
  the posture, never widen it.
- **Detect:** for each value classified into a security posture, apply the
  case/encoding/normalization variants the platform's own resolver accepts
  (`LocalHost`, `127.000.0.1`, a trailing dot, percent-encoding) and check the
  classification matches the resolved target.
- **Fix:** normalize with the same rules as the resolver before classifying;
  test one variant per normalization rule.

### E9. Asset uses a source the shipped allowlist policy forbids
- **Why:** a static policy (CSP, import allowlist, dependency allowlist)
  promises a capability set; an asset quietly uses something outside it. The
  browser/runtime enforces it, so the decoration or module silently never
  loads — no error reaches the build.
- **Detect:** cross-check every policy directive list against what the assets
  actually reference: `url(...)`/`data:` URIs in stylesheets under `img-src`,
  external scripts/styles under `script-src`/`style-src`, network origins under
  `connect-src`.
- **Fix:** either bundle the resource from an allowed source, or widen the
  policy deliberately with a comment — never leave the dead reference.

### E10. State or control reachable through only one interaction modality
- **Why:** an interaction wired only to pointer events (drag on a
  non-focusable element) is unreachable by keyboard; a live region hidden
  with `display:none` announces nothing exactly while the state it announces
  is active. The visual UI works, automated checks stay green, whole user
  groups are locked out.
- **Detect:** for each state change: grep `draggable`/pointer-only handlers
  for a keyboard twin (focusable element + key handler over the same code
  path); grep `aria-live`/`role="status"` targets for `display:none` toggles.
- **Fix:** give the control a focusable handle that reuses the pointer path's
  staging/commit logic; announce through an always-in-tree live region.

### E11. Route missing the auth dependency its siblings have
- **Why:** in frameworks where auth is a per-route dependency, one route
  that forgets it is public, and nothing fails: the UI never calls it
  unauthenticated, so no test notices.
- **Detect:** parse the route modules (AST, not grep) and list every
  route-decorated handler whose parameters and decorators carry no auth
  dependency. Strike the public-by-design ones (health, login, OAuth
  callbacks, public config, websockets that authenticate in the first
  message, token-carrying challenge flows); every remaining hit is a
  candidate. Probe it unauthenticated on the real app.
- **Fix:** add the dependency the neighbouring routes use (least privilege
  for debug routes); prove 401 without credentials and success with them.

### E12. Route guarded by a fixed public credential and reachable off-host
- **Why:** a route that accepts a fixed placeholder credential in place of a
  real secret is safe only when it is reachable from the local host. A
  placeholder shipped in client configs is effectively public. Once the
  listener binds a non-loopback address (a "listen on all interfaces"
  setting), anyone who reaches the port can use the route.
- **Detect:** grep for constant tokens compared against `Authorization` or
  API-key headers; for each guarded route, find the listener's bind address
  setting and whether a non-loopback value is allowed. Check how the handler
  learns the peer address: an optional extractor that is absent when the
  server is built without connect info skips the check (fails open).
- **Fix:** refuse non-loopback peers on that route (normalise IPv4-mapped
  IPv6 first), and make the peer address a required input so a server built
  without it fails closed. Test from the host's own LAN address with the
  listener on all interfaces, and assert the upstream is never called.

### E13. CI workflow that hands untrusted input a privileged token
- **Why:** a workflow runs with a repository token and often secrets. Third-
  party actions referenced by a tag or branch run whatever that ref points
  to next; a workflow without `permissions:` gets the repository default,
  which may be write-all; a `pull_request_target` or `workflow_run` workflow
  that checks out the pull request's head runs a stranger's code with that
  token; an event field (PR title, branch name, commit message) expanded
  with `${{ }}` inside `run:` becomes shell source; a checkout that
  persists credentials leaves the token on disk for every later step and
  uploaded artifact.
- **Detect:** `scripts/ci_hardening.py` for a first pass; `zizmor` and
  `actionlint` when installed. Other CI systems have the same classes:
  unpinned images or orbs, jobs for forked PRs that receive secrets,
  untrusted variables interpolated into scripts.
- **Fix:** pin to a full commit SHA with the version in a comment (let the
  dependency bot move it); set `permissions: contents: read` at the top
  and widen per job; pass event fields through `env:` and quote the
  variable; keep privileged triggers away from PR code (treat artifacts from
  the untrusted run as data); `persist-credentials: false` unless a later
  step pushes.

### E14. Secret committed to the tree or its history
- **Why:** a credential in Git is readable by everyone who can clone, in
  every fork and cached copy, for as long as the history exists; deleting
  the file later does not revoke it.
- **Detect:** `gitleaks git --redact` or `trufflehog git --only-verified`
  over the whole history; also tracked env files, sample configs holding
  real-looking values, and test fixtures with live tokens. Distinguish test
  placeholders from real keys by format and by whether the provider issues
  that shape, never by trying the key.
- **Fix:** report the file, line and secret type, never the value (redact it
  in notes and the report too). Rotation is the real fix and is the owner's
  decision: recommend it. Remove the value from the tree and add the path to
  ignore rules; rewrite history only when the project's rules and the user
  call for it (see the Rules in SKILL.md).

## Failure semantics

### F1. Post-success housekeeping that can flip the outcome
- **Why:** cleanup or garbage collection after a successful publish or commit
  raises, and the run is recorded as failed although the work landed.
- **Detect:** code after the commit/publish point inside the same
  try/except that sets the run status.
- **Fix:** make post-success steps non-fatal: catch, log as warning, keep the
  success status. Test with a failing housekeeping step.

### F2. Expected unavailability logged as a crash
- **Why:** known "not ready yet" conditions logged with full stack traces
  drown real errors and train people to ignore the log.
- **Detect:** `logger.exception` / stack-trace logging on paths that handle
  an expected, documented condition (dependency still starting, nothing
  published yet).
- **Fix:** log a warning without a traceback for the known condition; keep
  tracebacks for the unexpected.

### F3. Duplicated error-to-response mapping across handlers
- **Why:** copies drift; the same failure gets different status codes or
  messages on different routes.
- **Detect:** repeated try/except (or equivalent) blocks mapping the same
  exception types to responses in several handlers — including handlers that
  honor an optional presentation field the others ignore.
- **Fix:** extract one helper or exception handler; test it once.

### F4. Strict helper or assertion that raises on wire-controlled input
- **Why:** a helper chosen for a security or semantics property (constant-time
  compare, strict parse) documents a precondition the wire does not honor:
  headers, cookies, URLs and JSON bodies can carry any bytes, and the helper
  raises on a whole input class instead of answering "not equal" — turning a
  bad request into a 5xx and polluting error logs. A bare `assert` (or
  equivalent invariant check) on a request field does the same, and vanishes
  entirely under optimized builds.
- **Detect:** for each such helper, trace its inputs back to the transport;
  check the input domain it can raise on against what an attacker can send
  (non-ASCII strings for byte comparators, malformed encodings for decoders).
  Grep handlers for `assert` on request data or optional-field combinations.
- **Fix:** normalize or encode both sides so the precondition always holds
  (the compare stays constant-time; malformed input simply never matches);
  validate request fields explicitly and answer 4xx. Add a test asserting
  the normal failure status, not a 500.

### F5. Guard or audit scoped narrower than the surface it protects
- **Why:** the mechanism exists — a single-flight limiter, an audit tool —
  but covers some paths to the operation (or some pages of the UI) and not
  others, so the unguarded sibling quietly allows the pile-up or defect the
  guard exists to prevent.
- **Detect:** for each guarded operation, enumerate every route, command and
  handler that reaches it and check each enters the same guard kind; for each
  audit tool, list its scan surface and grep the excluded surface for the
  patterns it detects. Also compare CI jobs that claim to run the same suite:
  a second job that omits the services or env the first job provides lets
  tests that skip when a dependency is missing pass silently.
- **Fix:** route every entry point through the same guard, or widen the scan
  surface; test one sibling entry point for the refusal. Give a second CI
  job the same services and env as the job it claims to repeat.

### F6. Verification harness binds a fixed local port
- **Why:** the harness works in CI (fresh runners) and fails confusingly on
  dev machines, where the fixed port is taken by another service — the
  failure points at the wrong component (the request 401s or refuses, not
  "port in use").
- **Detect:** grep smoke/e2e scripts and CI steps for literal `127.0.0.1:<n>`
  and `localhost:<n>` values the harness both binds and dials.
- **Fix:** ask the OS for a free port once, export it, and use the variable
  on both sides; keep the dial and bind from two spellings of the number.

### F7. Reject or drop path that never answers the waiting caller
- **Why:** in a pipeline where a caller waits for a reply (queue worker,
  RPC, streaming response), a branch that rejects, drops or filters a
  request — too long, invalid, over quota — and only logs leaves the caller
  waiting forever and leaks its per-request state.
- **Detect:** in each stage that consumes requests, list every early
  `return`/`continue`/`drop` branch and check it emits the terminal message
  (error or finished) the caller waits for; follow the request id to the
  waiter.
- **Fix:** send the terminal reply (error, or a finished marker) on every
  exit path; test that the reject branch produces exactly one terminal reply.

### F8. Test reset that misses one component's state directory
- **Why:** a shared "reset the fake home" helper lists the state directories
  it clears; a component added later is not in the list, so files written by
  one test leak into the next. The leak surfaces as order-dependent failures
  (a test passes alone and fails in the full run) or, worse, as a test that
  passes only because an earlier test left state behind.
- **Detect:** list every config or state path the code resolves under the
  fake home (grep `home.join(`, `expanduser`, path helpers per component) and
  diff it against the reset helper's list. A test that passes when filtered
  to itself and fails in the full file is the symptom.
- **Fix:** add the missing directories (or clear the whole fake home); keep
  the list next to the path helpers so a new component updates both.

### F9. Unknown option silently ignored, falling through to a destructive default
- **Why:** a script that parses its arguments by hand often keeps only the
  flags it knows and drops anything else that starts with `-`. When the
  no-argument default rewrites or deletes a whole tree ("regenerate
  everything"), a mistyped selector (`--only=x` for a positional target) or
  a plain `--help` runs that default on every file, and nothing reports the
  mistake.
- **Detect:** for every CLI that writes, read how it filters `argv` and what
  it does with no positional target; run `--help` and a made-up option
  against a throwaway copy of the tree (copy the script beside a temp tree,
  never against the real checkout) and check `git status` stays clean.
- **Fix:** print usage for `-h`/`--help` and exit non-zero on any unknown
  option before touching files (or switch to the standard argument parser).
  Test it on a temp tree with a sentinel file that must stay unchanged.

## Dead code and structure

### D1. Unreferenced functions, methods and modules
- **Why:** dead code misleads readers and reviewers and rots silently.
- **Detect:** a dead-code tool (see `scripts/tool_hints.sh`), then grep
  across code, tests, configs, docs, string dispatch and entry-point
  declarations — including CSS rules for element types no template emits and
  exports no importer names. Check `false-positives.md`.
- **Fix:** delete; remove its tests and doc mentions in the same change.

### D2. Indirection that adds nothing
- **Why:** a module whose name suggests a shared role but which has one
  consumer, a wrapper that only forwards its arguments, or an interface with
  one implementation and no test double adds a hop to every read and
  invites wrong reuse.
- **Detect:** modules imported from exactly one place (excluding tests);
  functions and classes whose body only calls one other callable with the
  same arguments; interfaces or abstract bases with a single implementer.
  Keep seams that exist for tests, plugins or a published API.
- **Fix:** fold into the consumer, call the target directly, or rename to the
  real scope.

### D3. Helpers kept alive only by tests
- **Why:** tests pass against a helper production no longer uses, so they
  verify nothing real.
- **Detect:** functions whose only references are in test files.
- **Fix:** delete both, or make production use the helper.

### D4. Tests the runner never collects, or that cannot fail
- **Why:** the suite looks covered but a test never runs under the runner:
  module-level code (or a decorator that runs the function at import) does
  the work during import and crashes collection or hides the test; a
  decorator returns `None` so the name is gone; the body only logs or prints
  and has no assertion.
- **Detect:** compare the runner's collected count per file with the test
  functions in it (`pytest --collect-only -q`, `--listTests`); grep test
  files for code at import time and "run if main" helpers called without
  the module name; grep test bodies without any assertion.
- **Fix:** make import side-effect free so the runner collects the test, and
  add assertions on the observable result.

### D5. "One-time" migration removed while a released upgrade still needs it
- **Why:** a startup pass named or commented as a one-off fix for
  development builds can also do work every real upgrade relies on (sharing,
  backfilling or re-linking rows that a schema migration recreated). Deleting
  it on the strength of its name silently drops that work for users upgrading
  from the last release.
- **Detect:** for each startup pass guarded by a "done once" flag, find which
  rows it touches and where those rows come from on an upgrade from the last
  released version: a migration that drops and rebuilds a table, or startup
  imports that only save rows, often leave the pass as their only follow-up.
  Run the real startup entry point on a fixture shaped like the released
  version's state, not only the service functions.
- **Fix:** keep the work, scoped to what it must cover (for example, rows
  that are new since startup began), or move it into the import paths; add
  a test through the real startup entry point that fails without it.

### D6. Duplicated blocks that must change together
- **Why:** a fix lands in one copy and the others keep the bug; reviewers
  cannot tell which copy is canonical.
- **Detect:** a clone detector (`jscpd`, or the language's own), then for
  each clone ask whether the copies change for the same reason (git log on
  both). Look-alike code with different reasons to change is not a finding.
- **Fix:** extract one helper for copies that must stay identical; leave the
  rest and say why.

### D7. Option or feature flag that never varies
- **Why:** each option doubles the paths to test; a branch nobody ever
  selects rots, and readers keep reasoning about it.
- **Detect:** for each config option, env var or feature flag, list every
  place that sets it (configs, deploy manifests, env templates, CI, tests,
  docs offering it to users). Only the default ever used, or a flag fully
  rolled out long ago (git log on its last change), is a candidate.
- **Fix:** remove the option and its dead branch. If it is documented to
  users, removing it is a user-visible change: report it for a decision.

### D8. Commented-out code
- **Why:** it looks like a pending decision, drifts from the live code, and
  is never compiled or tested; Git already keeps the old version.
- **Detect:** runs of comment lines that parse as code (statements, imports,
  calls, closing braces), outside docstrings and labelled examples.
- **Fix:** delete it; when it records a reason, keep one prose line saying
  so.

### D9. CI transfers tracked data no job reads
- **Why:** large archives, fixtures or binaries committed to the tree are
  downloaded by every checkout (a shallow clone still fetches the whole
  current tree), so each run pays minutes and transfer, and billed runners
  pay money, for bytes no step opens.
- **Detect:** list the biggest tracked paths (`git ls-files -z | xargs -0 du -k | sort -n |
  tail`, or `du -sh` per top-level directory) and grep the
  test suite, build contexts and workflow steps for each one. Path filters
  that skip runs when only those files change do not help: the runs that do
  start still fetch them.
- **Fix:** sparse checkout that excludes them (non-cone patterns such as
  `/*` and `!/archive/`), or check out only the build context a job uses;
  first prove no test reads them. Moving them out of history (LFS, release
  assets) is a rewrite and the owner's decision.

## Naming

### N1. Names from a previous architecture
- **Why:** names describing the old storage model, old tables or old roles
  mislead every new reader.
- **Detect:** after a migration, grep for old-architecture vocabulary in
  identifiers, file names, log messages and docs.
- **Fix:** rename everywhere in one change (code, tests, docs, all languages).

### N2. Names that collide with tool conventions
- **Why:** a non-test function named like the test runner's discovery
  pattern (e.g. `test_*` in a library module) gets collected or confuses
  readers; similar for other convention-driven tools. Importing such a
  helper by name into a test module makes the runner collect it as a test
  and fail on its parameters.
- **Detect:** grep non-test code for discovery patterns of the test runner,
  task runners and plugin loaders, and test modules for imports of them.
- **Fix:** rename, or import it under a non-matching alias.

### N3. Help or description text that names the wrong thing
- **Why:** a CLI help string describing the implementation instead of what
  the command shows or does misleads users.
- **Detect:** read every `--help` output against what the command actually
  prints or changes.
- **Fix:** describe the user-visible effect.

## Docs vs code

### C1. Listings, layout trees and links that are stale
- **Why:** a listing or link naming deleted files, an anchor to a renamed
  heading, a repository-layout tree missing the lockfile or workspace config
  the same doc tells readers to use — or an enumeration missing newer
  members (commands accepting a flag, providers in a wizard, env vars in a
  "the set" note, table columns, exit conditions in a help string) — breaks
  trust in the whole doc and steers users off the real surface.
- **Detect:** `scripts/doc_paths.py` for file paths, links and anchors, then
  `git log --oneline -1 --diff-filter=DR -- <path>` (or `git log -S<name>`)
  to find the commit that moved or removed it and what replaced it; for every doc or help
  text that enumerates members of a set, diff the enumeration against what
  the code actually offers (parser, registry, schema, renderer).
  Compare each layout tree with files the same document references
  elsewhere and with the actual tree.
- **Fix:** update the enumeration or link; prefer fewer, accurate listings,
  and drop claims of completeness a tree cannot keep.
- **Variant:** commands that spell out where a plugin, skill or package
  lands once installed (`$APP_HOME/<kind>/<old-dir>/scripts/x`) survive a
  move or merge of the source tree and fail only at run time. Run the real
  installer into a temp home and resolve every such path against it; a
  test doing exactly that guards the whole class.

### C2. Endpoint tables describing old behaviour
- **Why:** e.g. routes documented as static files that are now
  server-rendered, or missing routes.
- **Detect:** diff the route registry against the endpoint tables (method,
  path, behaviour).
- **Fix:** regenerate or update the tables.

### C3. Comments stating a default or fallback that the expression no longer has
- **Why:** readers configure deployments from comments.
- **Detect:** grep comments near env-var reads and default arguments
  (ports, paths, fallbacks) and compare with the expression.
- **Fix:** correct the comment, or drop it if the code is self-explanatory.

### C4. Usage text that suggests a harmful command
- **Why:** e.g. telling the user to start a second instance of a singleton
  process, or to run a destructive command in the documented context.
- **Detect:** read docstrings, usage blocks and README command snippets in
  the context where they apply.
- **Fix:** give the safe command for that context.

### C5. Docstrings describing call chains or data flow that no longer exist
- **Why:** wrong mental models cause wrong fixes.
- **Detect:** for each docstring naming other modules or steps, check the
  imports and calls really exist.
- **Fix:** rewrite or shorten.

### C6. Translations missing sections, rows or caveats
- **Why:** readers of the translation get a different, often unsafe, story.
- **Detect:** `scripts/doc_translations.py`, then compare content of
  sections flagged or recently changed in the primary language.
- **Fix:** bring every language to parity in the same change.
- **Variant:** a cross-document pointer quotes a section title from a
  translation where that heading reads differently. Check every quoted
  heading against the target document's actual heading.

### C7. Claims about what a volume, directory or log holds
- **Why:** operators rely on them for backups, cleanup, debugging and sandbox
  boundaries. A read-only checkout mount can still expose ignored credentials;
  host permission mappings may not provide the expected read isolation.
- **Detect:** trace actual writers and inspect the complete mounted input set,
  including ignored files. Verify secret/user-state directories are absent
  rather than opening their contents or trusting read-only/UID labels.
- **Fix:** make the claim exact; pass only tracked or allowlisted source into
  test sandboxes and keep credentials outside those inputs.

### C8. Exhaustive claims broader or stricter than the code
- **Why:** "only these paths are served" or "refuses to start if..." are
  security- or ops-relevant promises; a catch-all mount or a per-job check
  falsifies them.
- **Detect:** grep docs for "only", "never", "always", "refuses", "all";
  check each against the code path.
- **Fix:** make the claim exact, or make the code match it if that was the
  intent (then it is a behaviour change: test it).

### C9. Per-instance input documented as coming from a shared config
- **Why:** contradicts deployment docs that forbid putting it there; leads
  to every instance getting the same value.
- **Detect:** for each documented config key, check whether it is per
  instance/invocation and where the deployment docs say it must come from.
- **Fix:** document the real source (CLI flag, env var per instance).

### C10. Sample commands that do not work where they are shown
- **Why:** a fenced sample that does not parse, a "then run" command
  attached to a mode that does not provide the process, port or file it
  uses, or a relative path resolved from a working directory the process
  does not have (an image whose `WORKDIR` is not the reader's checkout)
  fails on copy-paste and makes the surrounding document untrustworthy.
- **Detect:** parse fenced samples in the language they claim; for each
  command introduced as the next step, check that the preceding mode
  actually leaves what that command needs; for each invocation, find the
  process working directory (image `WORKDIR`, container `-w`, tool default)
  and resolve every path argument from there. A file that lives only under
  a mount must be addressed from that mount.
- **Fix:** make the sample valid where it sits, attach each command to the
  mode that supports it, and write paths from the directory the process
  actually uses.

### C11. Documented runtime contract with no automated proof
- **Why:** a behaviour the docs promise as a contract (a repair path, a
  fallback profile, a refusal) that no test or CI step exercises rots
  silently: the docs stay true only until an unrelated change breaks it, and
  the break lands in production, not CI.
- **Detect:** for each docs claim written as an invariant ("must", "refuses",
  "always drops to", "repairs"), search tests and CI for the scenario that
  proves it; claims whose proving scenario exists in no file are candidates.
- **Fix:** add the smallest CI step or test that boots/drives the contract
  and asserts its observable end state; or demote the doc claim to what is
  actually proven.

### C12. Syntax newer than the oldest interpreter that will run it
- **Why:** the formatter rewrites source into syntax the project's declared
  minimum cannot parse, or a script uses features of a newer interpreter
  than the platform ships (`#!/usr/bin/env bash` is bash 3.2 on stock
  macOS: `${var,,}`, `declare -A`, `mapfile`, and an empty `"${arr[@]}"`
  under `set -u` all abort). CI on a newer interpreter stays green; the
  user's machine fails, sometimes after a destructive step already ran.
- **Detect:** compare the formatter's target version with the package's
  minimum language version, and compile a rewritten file at that minimum.
  Compare documented runtime minima with locked dependency manifests and
  package-manager lockfile formats, not just the application's own manifest.
  Run shell scripts with the oldest stock shell of each supported platform
  (`/bin/bash` on macOS), answering every prompt branch, with external
  commands stubbed on `PATH` so nothing real runs.
- **Fix:** raise the declared floor, or keep to the older syntax (case
  patterns like `^[Yy]([Ee][Ss])?$` instead of `${var,,}`;
  `${arr[@]+"${arr[@]}"}` for possibly empty arrays). Do not commit a form
  the formatter will rewrite on the next run.

### C13. CI change filters naming paths that no longer exist
- **Why:** a step that runs only when listed paths change stops triggering
  for the file it meant once that file moves; nothing errors. Copies of a
  step (per-platform mirrors, a second pipeline file) miss the rename the
  original got, so the gap hides in the copies. Cache keys built with
  `hashFiles(...)` fail the same way: a missing file is hashed as nothing,
  so the cache stops being invalidated by the file it meant.
- **Detect:** `scripts/ci_paths.py`; for each hit, `git log --diff-filter=DR
  -1 -- <path>` and `git show -M --stat <sha>` give the destination.
- **Fix:** map a moved path to its destination (drop the line when the
  destination is already in the same list); delete entries for files
  removed outright or never created. Do not dedupe or normalize other
  entries in the same pass.

### C14. Committed generated files out of date
- **Why:** a checked-in API schema, client, protobuf output, docs page built
  from `--help`, or snapshot is read as the truth by people and tools; once
  its source changes without a rebuild, both drift silently.
- **Detect:** find generated files (headers saying so, generator configs,
  task-runner targets), regenerate them in a scratch copy with the project's
  pinned generator, and diff against the committed copy.
- **Fix:** regenerate and commit the output with its source change; when
  drift recurs, suggest a CI step that regenerates and fails on a diff.

### C15. Environment variables read but undocumented, or documented but unread
- **Why:** an operator cannot set a variable nobody documented, and keeps
  setting one the code stopped reading, believing it still takes effect.
- **Detect:** `scripts/env_vars.py` compares literal reads with env
  templates, deploy files and docs. Then check variables read through
  settings classes (field names become env names, often with a prefix) and
  names built at run time by hand.
- **Fix:** add the missing variable to the template and docs with its
  default; delete template and doc entries for variables nothing reads, or
  restore the read if dropping it was the bug.

## Dependencies

### P1. Declared dependencies never imported, and imports nothing declares
- **Why:** unused dependencies add install time and attack surface; an
  import satisfied only by another package's transitive dependency breaks
  when that package drops it.
- **Detect:** `deptry`, `knip`, `go mod tidy -diff`, `cargo machete` (see
  `scripts/tool_hints.sh`). Confirm each hit: plugins loaded by name, CLI
  tools called from scripts, type stubs, peer and build-time dependencies,
  and optional extras look unused to these tools.
- **Fix:** remove the unused one; declare the transitive one directly.

### P2. Manifest and lockfile out of step
- **Why:** a frozen install in CI fails, or a non-frozen one resolves
  different versions than developers tested.
- **Detect:** the package manager's frozen or check mode (`npm ci`,
  `uv lock --check`, `poetry check --lock`, `cargo metadata --locked`,
  `go mod tidy -diff`); check that CI installs in frozen mode at all.
- **Fix:** regenerate the lockfile with the project's pinned package-manager
  version, changing nothing else; do not upgrade unrelated packages in the
  same change.

### P3. Dependency with a known vulnerability
- **Why:** a published advisory with a fixed version is the cheapest exploit
  path into an application.
- **Detect:** `osv-scanner`, `pip-audit`, `npm audit`, `govulncheck` (it also
  reports whether the vulnerable code is reachable), `cargo audit`. Note
  whether the package ships to users or is dev-only.
- **Fix:** move to the smallest fixed version in the same major and run the
  full suite. Major upgrades, replacements for unmaintained packages and
  accepting a risk are the user's decisions: report them with advisory IDs.
