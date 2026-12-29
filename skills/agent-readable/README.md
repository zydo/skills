# agent-readable

Lets coding agents look up an API as it really is in your project, instead of
guessing from memory. The lookup covers the live signatures, the installed
version's behavior, and notes the author left for agents. It also shows how to
document your own APIs so agents use them correctly.

Agent instructions live in [SKILL.md](SKILL.md).

## Install

```
npx skills add zydo/skills --skill agent-readable
```

or

```
gh skill install zydo/skills agent-readable
```

## Supported

- **Python:** the [`agent-readable`](https://pypi.org/project/agent-readable/)
  library, on Python 3.11 or later. Call `agent_help(obj)` in code, or run the
  `agent-readable module:Name` command-line tool, for example as a one-off
  through `uvx agent-readable ...`.
- **TypeScript and JavaScript:** the
  [`agent-readable-ts`](https://www.npmjs.com/package/agent-readable-ts)
  library, on Node 22 or later. Call `agentHelp(obj)` in code, or run the
  `npx agent-readable-ts package:Name` command-line tool, which also reads
  type signatures from `.ts` source.

## Use it for

- **Inspecting an API** in the project's own environment, so signatures match
  the installed version. Importing a module runs its code, so untrusted
  packages are read as source instead.
- **Documenting an API** with docstrings or JSDoc first, then short agent notes
  for rules that span methods, such as call order and cleanup.

See the [Python](references/python.md) and
[TypeScript](references/typescript.md) guides.
