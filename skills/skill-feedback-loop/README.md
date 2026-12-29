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

The [authoring helper](scripts/feedback.py) needs Python 3.11 or later and
no packages. Git is optional with an explicit GitHub repository.
From this skill's directory, preview a change with

```sh
python3 scripts/feedback.py install path/to/skill --repo example/reports --dry-run
```

## Repository checks

CI can check that the instructions stay intact, even for a single skill. See
the [maintenance instructions](SKILL.md#maintain-the-installation) to set up a
read-only audit. The helper edits only local Markdown, and the audit compares
text. Neither can make a host follow the instructions.
