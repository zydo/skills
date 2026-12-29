# skill-feedback-loop

Give users of your Agent Skills a way to contribute improvements. After a
task, the agent can offer to report a reproducible problem or submit a
tested fix. It asks first and names the GitHub repository. The instructions
travel with each skill. Users need no extra plugin or background service.

## Install

```
npx skills add zydo/skills --skill skill-feedback-loop
```

or

```
gh skill install zydo/skills skill-feedback-loop
```

## Try it

Ask your agent to audit a collection without editing it, or to add
feedback to a new skill and verify the destination. For example,
“Add feedback to skills/export-report for example/reports. Show the diff.”

The [authoring helper](scripts/feedback.py) uses Python 3.11+ with the
standard library. Git is optional with an explicit GitHub repository.
From this skill's directory, preview a change with

```sh
python3 scripts/feedback.py install path/to/skill --repo example/reports --dry-run
```

## Repository checks

Even a repository with one skill can check its feedback instructions in CI.
The helper's `install` command edits the skill only. For a custom template, use
one `{{UPSTREAM_URL}}` placeholder or one rendered URL and pass `--repo`
to check the destination. Review custom instructions manually.
When CI changes are in scope, follow the
[maintenance instructions](SKILL.md#maintain-the-installation) to configure
a read-only audit against a reviewed template and an explicit repository.
Keep the helper and template outside the distributed skill.

The helper edits local Markdown only. Audit checks text consistency.
Agents still need to review the destination and behavior. The instructions
cannot enforce permissions on a host that ignores them.
