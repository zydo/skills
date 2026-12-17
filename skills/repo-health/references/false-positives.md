# False positives

Things dead-code and static-analysis tools flag that are in fact used.
Check this list before deleting or "fixing" a static-analysis hit. Each
entry: **Pattern → Why it is used → How to confirm**.

### FP1. Route handlers and middleware registered by decorators
- **Why used:** the framework calls them through the decorator's registry;
  nothing references the name directly.
- **Confirm:** the function carries a route/middleware/event decorator, or
  is passed to a registration call.

### FP2. Schema or settings model fields read by the framework
- **Why used:** serialization, validation and env loading read fields by
  name or reflection.
- **Confirm:** the class derives from a schema/settings base; check whether
  the field name appears in env templates, config files or API payloads.

### FP3. Typed-dict or state-graph fields set by one node and read by another
- **Why used:** access is by string key across functions, so no symbol
  reference links writer and reader.
- **Confirm:** grep the field name as a string key (`["name"]`, `.get("name")`,
  returned dict literals).

### FP4. Framework hook methods
- **Why used:** lifecycle hooks (`setUp`, `__enter__`, `on_startup`,
  `componentDidMount`, `dispose` ...) are called by the framework or runtime.
- **Confirm:** the name matches a documented hook of the base class or
  protocol.

### FP5. Test-only hooks that tests really use
- **Why used:** fixtures, test seams and reset functions exist for tests
  by design.
- **Confirm:** tests reference them, and production code does not need to.
  (Contrast with checklist D3, where production uses something else.)

### FP6. Dataclass fields filled from database rows
- **Why used:** rows are unpacked into the dataclass by column name
  (`Model(**row)`); fields look unread but must exist for the constructor.
- **Confirm:** find the construction site from query results; removing the
  field would break unpacking or the column list.

### FP7. Loop variable closed over, then read before it changes
- **Why used:** a nested function defined in a loop is flagged as seeing
  the final value of the loop variable, but it runs to completion before
  the next assignment.
- **Confirm:** the function is called synchronously, or every task it was
  submitted on has finished, before the loop assigns that name again.

### FP8. Doc-path hits that are not repository files
- **Why used:** an inline code span can name a system header, a dotted
  configuration key, a filename the program creates when it runs, or a
  path in another repository or registry (an upstream project's
  `examples/`, a container image `org/name` whose org matches a local
  directory).
- **Confirm:** the repository is not supposed to contain that token. A
  standard-library header, a field path, or a CLI argument produced at
  runtime is not a missing file.

### FP9. Doc flags or env vars that belong to another tool
- **Why used:** a command line in the docs mixes the project's flags with
  those of curl, a profiler, a job scheduler, a package manager or a
  competing product, and shell variables can share the project's prefix.
- **Confirm:** read the command the flag sits in; only flags passed to the
  project's own entry points, and variables the project reads, are findings.
  A flag missing from the parser can still be valid when the command
  forwards unknown arguments to an underlying tool (e.g. a build command
  that passes extra args to `docker build`); check for that before flagging.

### FP10. Stale references inside docs marked historical
- **Why used:** a design note or paper summary flagged as historical
  ("no longer describes the code") keeps its original file names on purpose.
- **Confirm:** the doc carries such a banner or lives under an archive
  directory; leave it unless the banner is missing. The same holds for
  generated snapshots pinned to a date or commit (threat models, audit
  reports): hand-patching their numbers makes the header false. Report the
  drift and suggest regenerating instead.

### FP11. Validator or compiler outside the project's version contract
- **Why:** an old validator schema can reject a newly supported workflow key;
  a newer compiler can introduce warnings absent from the pinned toolchain.
- **Confirm:** run the pinned toolchain, and verify disputed configuration
  against the current authoritative schema before changing it. Do not delete
  a supported option merely to make an outdated local validator pass.

### FP12. Links a docs-site generator resolves at build time
- **Why used:** site generators rewrite links: a route-style link without
  `.md`, a `../` resolved from the page URL rather than the source file
  (directory URLs), a link to a page or asset the build produces, or a
  placeholder in a template (`chXX/`, `URL`).
- **Confirm:** the doc lives under the generator's source directory and the
  built site serves the target; check the generator's link-resolution
  settings before "fixing" the link to its source path. A doc also read on
  the Git host still needs a link that works there.

### FP13. Environment variables read by a library, framework or child process
- **Why used:** an ORM reads `DATABASE_URL`, a bundler inlines variables with
  a reserved prefix, a cloud SDK reads its credential variables, and a
  script sets a variable only for a subprocess it starts; none of these is a
  literal read in the project's own code.
- **Confirm:** the library's docs name the variable, or the project passes an
  environment to a subprocess that reads it. Keep it documented; it is not
  a stale entry.

### FP14. Workflow hardening hits the workflow needs
- **Why used:** a checkout that keeps credentials because a later step
  pushes or tags; a `pull_request_target` workflow that only labels or
  comments and checks out the base, never the head; an expression in `run:`
  over values only maintainers control (`workflow_dispatch` inputs,
  repository variables).
- **Confirm:** read the later steps and who can trigger the event. A
  project that pins first-party actions by tag on purpose is a policy:
  report it once, not per line.
