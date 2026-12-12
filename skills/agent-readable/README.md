# agent-readable

Lets coding agents look up an API as it really is in your project, instead of
guessing from memory. The lookup covers the live signatures, the installed
version's behavior, and notes the author left for agents. It also shows how to
document your own APIs so agents use them correctly.

The operational instructions for AI agents live in [SKILL.md](SKILL.md).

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
  library. Call `agent_help(obj)` in code, or run the
  `agent-readable module:Name` command-line tool, for example as a one-off
  through `uvx agent-readable ...`.
- **TypeScript and JavaScript:** the
  [`agent-readable-ts`](https://www.npmjs.com/package/agent-readable-ts)
  library, on Node 20.6 or later. Call `agentHelp(obj)` in code, or run the
  `npx agent-readable-ts package:Name` command-line tool, which also reads
  type signatures from `.ts` source.

## What it covers

- **Inspecting an API:**
  - do it in the project's own environment, so the result matches the
    installed version;
  - treat live signatures as ground truth and author notes as guidance;
  - inspect source rather than importing code that is untrusted, or that
    starts services when imported.
- **Documenting an API:**
  - docstrings or JSDoc first;
  - agent notes only for rules that span methods, such as call order,
    preconditions and cleanup;
  - custom help only when the generated summary cannot express the intended
    use.

The language-specific details are in [references/python.md](references/python.md)
and [references/typescript.md](references/typescript.md).
