#!/usr/bin/env bash
# Install into an isolated project using the public source, then compare tracked content.
set -euo pipefail
root=$(git rev-parse --show-toplevel)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"
git init -q
npx --yes skills@1.11.0 add zydo/skills --skill '*' -a codex -y
cd "$root"
while IFS= read -r -d '' path; do
  cmp "$path" "$work/.agents/$path"
done < <(git ls-files -z skills/)
cd "$work"
skill=.agents/skills/minimal-web-stack
node "$skill/scripts/scaffold.mjs" demo --profile lite
node "$skill/scripts/audit.mjs" demo
