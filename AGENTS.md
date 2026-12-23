# Working in this repository

Each directory under `skills/` is independently versioned. Its `SKILL.md`
frontmatter is the source of truth for the version. There is no collection-wide
version.

## Adding a skill

- Match the frontmatter `name` to the directory name. Set the initial
  version to `0.1.0` using the nested YAML shown below.
- Include both installation commands in the skill's README, following an
  existing skill. Keep relative links inside the skill directory.
- Include the shared feedback section using the sync command below.
- Add a heading and short description to the root README, then refresh the
  badges using the command below.

```yaml
metadata:
  version: "0.1.0"
```

Pushing a new versioned skill to `main` publishes its first release. If the
user only wants a draft, keep it off `main` until publication is requested.

## Shared feedback section

Edit `skills/skill-feedback-loop/assets/feedback.md` for shared feedback
instructions. Keep `{{UPSTREAM_URL}}` in the template. The sync script
pins this collection to `zydo/skills` and accepts the template from HEAD
as the previous version. Review any conflicting edits before reconciling
them. Keep skill-specific content above the generated block. After
adding a skill or editing the template, run these commands and include the
updated `SKILL.md` files in the same change.

```sh
python3 .github/scripts/sync_shared.py --dry-run
python3 .github/scripts/sync_shared.py
python3 .github/scripts/sync_shared.py --check
```

## Choosing versions

Leave existing versions unchanged during ordinary edits. When the user asks
for a release, apply these rules to each skill independently.

1. If the user names skills, limit the release to those skills. Otherwise
   consider all changed skills.
2. Fetch tags with `git fetch origin --tags`. Find the highest numeric
   `<skill-name>-vX.Y.Z` tag for each skill. Compare that tag with the intended
   release contents under `skills/<skill-name>/`, including pending edits.
   Skip unchanged skills. Changes confined to the repository root or CI do
   not count.
3. **Default to a patch bump** even for new features. Use a minor or major
   bump only when explicitly requested. Flag potential breaking changes
   before publishing. Honor an exact requested version if it increases the
   existing version and the tag is unused.
4. If the intended version bump is already present, verify it and avoid
   bumping twice. Never move or overwrite a published tag.

| Request | Current | Next |
| --- | --- | --- |
| Release or patch | 0.2.7 | 0.2.8 |
| Minor | 0.2.7 | 0.3.0 |
| Major | 0.2.7 | 1.0.0 |

## Publishing and verifying

1. Update only the selected skills' quoted `metadata.version` values. Omit
   the leading `v`. Refresh the root README badges and preview the version changes
   from the repository root.

   ```sh
   uv run --with-requirements .github/scripts/requirements.txt python .github/scripts/release.py --update-readme
   uv run --with-requirements .github/scripts/requirements.txt python .github/scripts/release.py --base origin/main
   ```

2. Check the diff, run catalog validation and relevant tests, and commit the
   badges with the version changes. Write descriptive commit subjects because
   the changelog uses commits touching each skill's directory.
3. Push to `main` for publication unless the user requested local work only.
   Let the [release workflow](.github/workflows/release.yml) create the tags,
   release notes and individual ZIPs.
4. Verify CI and the release workflow. For each release, check the tag's
   commit, inspect the ZIP for the skill and `LICENSE`, and test the pinned
   install command from the release notes in a temporary project. Report
   release links, skipped skills and any failed checks.
