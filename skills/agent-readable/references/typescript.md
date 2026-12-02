## TypeScript — Inspect an API

```typescript
import { agentHelp } from 'agent-readable-ts';

console.log(agentHelp(SomeClass));        // class constructor
console.log(agentHelp(someInstance));     // instance — dispatches to its class
console.log(agentHelp(someFn));           // function or arrow function
console.log(agentHelp(someObject));       // plain object
```

### Install

```bash
npm install agent-readable-ts
```

Node 20.6+. `typescript` ships as a runtime dependency — the CLI uses it to parse
`.ts` source for type signatures; the programmatic `agentHelp()` is plain runtime
reflection and never invokes it.

### CLI usage

```bash
# List all exports of a package
npx agent-readable-ts commander

# Document a specific export
npx agent-readable-ts commander:Command

# Node builtin
npx agent-readable-ts node:fs:ReadStream

# Local TypeScript file (Node 22.18+ loads .ts natively; older runtimes need a tsx loader)
npx agent-readable-ts ./src/widget.ts:Widget

# Package not installed anywhere: opt in to on-demand fetch
npx agent-readable-ts --install left-pad
```

pnpm users: `pnpm dlx agent-readable-ts <target>` works the same way.

The CLI mitigates TypeScript's runtime reflection limits by parsing `.ts` source
directly or reading adjacent `.d.ts` declaration files for `.js` packages.

Packages installed in the current project resolve from its `node_modules` first —
even in a one-off `npx` run — so project dependencies need no `--install`. For
anything else the CLI refuses to fetch unless you pass `--install`, which runs
`npm install` with `--ignore-scripts` into an isolated cache
(`~/.cache/agent-readable-ts`, override
with `AGENT_READABLE_CACHE`) — never into the project's `node_modules`. Cached
packages load offline without needing `--install` again.

### TypeScript runtime limitations

TypeScript has fundamental reflection constraints that Python doesn't:

* Type annotations and return types are **unrecoverable from compiled JS** —
  the CLI's source-parsing fills this gap.
* Parameter names fall back to `arg0`, `arg1` when unavailable.
* Private TypeScript members detected via underscore prefix only (imperfect).
* JavaScript `#private` fields are completely unreflectable.
* Constructors and getters are not invoked during introspection.

When these constraints matter, prefer the CLI (`npx agent-readable-ts`) over the
programmatic `agentHelp()` — the CLI can read the original `.ts` source.

***

## TypeScript — Document an API

### JSDoc first

Document your public API with JSDoc. `agentHelp()` surfaces these alongside the
method signatures.

### `agentNotes()` — cross-method rules

Add an `agentNotes()` method for rules that span methods:

```typescript
import { AgentNoter } from 'agent-readable-ts';

class DatabasePool implements AgentNoter {
    constructor(config: PoolConfig) { /* ... */ }
    acquire(): Promise<Connection> { /* ... */ }
    release(conn: Connection): void { /* ... */ }
    shutdown(): Promise<void> { /* ... */ }

    agentNotes(): string {
        return `
- Always call \`release(conn)\` after every \`acquire()\`, even on error.
- Call \`shutdown()\` during graceful application teardown.

- Do not call \`acquire()\` after \`shutdown()\` — it throws.
- Do not share a \`Connection\` object across async tasks.
`;
    }
}
```

Notes **accumulate across the inheritance chain** in parent-to-child order —
collection is automatic, like Python's MRO: implement `agentNotes()` on each
class that has its own cross-method rules, and every class's section shows.

**Belongs here:** lifecycle/ordering, preconditions, cleanup, async/Promise
constraints, do/don't lists.

### Custom `agentHelper()` — rarely

Implements the `AgentHelper` interface and **replaces** the entire auto-generated
output. Use only when you have a fully hand-crafted usage guide to ship verbatim.

**Footgun:** If both `agentHelper()` and `agentNotes()` are defined on the same
class, `agentHelper()` wins and `agentNotes()` is dropped. The library emits a
warning via `setWarnOutput()`, but warnings can be silenced or swallowed in agent
shells. Treat "both defined" as a hard error. (Python differs: there,
`__agent_notes__` is always appended, even after custom `__agent_help__`.)
