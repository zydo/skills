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
- For Python helpers, require Python 3.11 or later and add the tests to the
  matrix in `.github/workflows/tests.yml`. When a runtime reaches end of life,
  raise the documented minimum and the CI version together.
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

Ordinary edits can accumulate without a version change. A requested release,
a new skill on main or any version bump triggers a full catalog review.

1. Run `git fetch origin --tags`. Compare each skill directory, including
   pending edits, to its own highest numeric `<skill-name>-vX.Y.Z` tag.
   Include changes from earlier pushes. Skip unchanged skills. Root and CI
   edits and version numbers alone do not count as skill changes.
2. Include every changed skill by default. A named version or bump applies
   to the named skill while all other changed skills receive a patch.
   Restrict scope only on an explicit request such as "only release foo".
   In that case pass `--only foo` to both commands below and put a
   `Release-Only: foo` trailer on the final commit pushed to main.
   Separate multiple names with spaces. Keep this trailer on the merge or
   squash commit too. Never use it to bypass a failed completeness check.
3. Start new skills at `0.1.0`. Default to a patch even for features.
   Flag possible breaking changes before publishing. Apply explicit minor,
   major or exact versions first, using a quoted `metadata.version` without
   a leading v. Verify each increases the previous version and is unused.
   Preserve an intended bump already present. Never move a published tag.

| Request | Current | Next |
| --- | --- | --- |
| Release or patch | 0.2.7 | 0.2.8 |
| Minor | 0.2.7 | 0.3.0 |
| Major | 0.2.7 | 1.0.0 |

## Publishing and verifying

1. Prepare missing patch bumps and README badges from the repository root.
   Preview the full plan before committing. Resolve any missing versions
   before pushing. CI validates the entire batch before publishing.

   ```sh
   uv run --with-requirements .github/scripts/requirements.txt python .github/scripts/release.py --prepare --base origin/main
   uv run --with-requirements .github/scripts/requirements.txt python .github/scripts/release.py --base origin/main
   ```

2. Check the diff, run catalog validation and relevant tests, and commit the
   README and generated `.github/badges/*.svg` with the version changes.
   Write descriptive commit subjects because the changelog uses commits touching each skill's directory.
3. Push to `main` for publication unless the user requested local work only.
   Let the [release workflow](.github/workflows/release.yml) create the tags,
   release notes and individual ZIPs.
4. Verify CI and the release workflow. For each release, check the tag's
   commit, inspect the ZIP for the skill and `LICENSE`, and test the pinned
   install command from the release notes in a temporary project. Report
   release links, skipped skills and any failed checks.
