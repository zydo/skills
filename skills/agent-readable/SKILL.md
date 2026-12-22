---
name: agent-readable
description: Inspect unfamiliar Python or TypeScript/JavaScript APIs in the target environment, including version-sensitive signatures and lifecycle rules. Use for agent-readable or agent-readable-ts and their hooks (agent_help, agentHelp, __agent_notes__, agentNotes, __agent_help__, agentHelper, AgentReadableMixin), or to document cross-method constraints that coding agents need to discover.
metadata:
  version: "0.1.0"
---

# agent-readable

- [Python](references/python.md) for `agent_help()`, the Python CLI, and authoring notes or custom help.
- [TypeScript and JavaScript](references/typescript.md) for `agentHelp()`, the CLI's type information, and authoring notes or custom help.

## Inspect an API

Use runtime inspection when the implementation, version, or call order could
change how you write the code. Run it in the project's existing environment so
the output reflects its resolved version, and check the deployed version when
it differs. For TypeScript signatures erased at runtime, use the CLI's source
or declaration inspection.

Importing a target executes its top-level code. For an untrusted target or an
import that may initialize services or change state, inspect source,
declarations, and tests. Use a one-off CLI for disposable examples. Reuse the
project interpreter and installed dependencies for project code.

Use live signatures and public members to establish the call shape. Treat
generated usage boilerplate and author notes as guidance. Confirm a disputed
behavior in source, tests, or a safe minimal probe.

## Document an API

Start with docstrings or JSDoc for individual methods. Add notes only when
callers need a rule that spans methods, such as ordering, preconditions, or
cleanup. Use custom help when the generated public API summary cannot express
the intended usage. Check the language-specific rules before combining custom
help with notes, since Python and TypeScript handle that combination differently.
