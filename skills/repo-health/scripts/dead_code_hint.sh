#!/bin/sh
# Detect the languages present in a repository and print the dead-code /
# unused-export tool commands that fit each one, noting which are installed.
#
# Usage: dead_code_hint.sh [REPO_ROOT]   (default: current directory)
#
# Suggests only: never installs or runs the tools. Output lines are
# `file:line: message` (the marker file that revealed the language, line 1).
# Exits 0 always.

root=${1:-.}
cd "$root" 2>/dev/null || { echo "$root:1: not a directory"; exit 0; }

have() { command -v "$1" >/dev/null 2>&1 && echo "installed" || echo "not installed"; }

# First file matching any of the given names: at the root first, then
# searched shallowly outside vendored or hidden directories.
marker() {
  for name in "$@"; do
    [ -f "$name" ] && { echo "$name"; return 0; }
  done
  for name in "$@"; do
    found=$(find . -maxdepth 3 \( -name node_modules -o -name vendor -o -name target \
      -o -name .git -o -name .venv -o -name venv \) -prune -o -name "$name" -type f -print 2>/dev/null | head -n 1)
    [ -n "$found" ] && { echo "${found#./}"; return 0; }
  done
  return 1
}

hint() { echo "$1:1: $2"; }

if f=$(marker pyproject.toml setup.py setup.cfg requirements.txt '*.py'); then
  hint "$f" "python: vulture . --min-confidence 60 (unused classes/functions only reach 60%)  (vulture $(have vulture)); ruff check --select F401,F811,F841 . (ruff $(have ruff))"
fi
if f=$(marker tsconfig.json package.json '*.ts' '*.js'); then
  hint "$f" "js/ts: npx knip  (unused files/exports/deps); npx ts-prune for TS exports (npx $(have npx))"
fi
if f=$(marker go.mod); then
  hint "$f" "go: deadcode ./... (deadcode $(have deadcode)); staticcheck -checks U1000 ./... (staticcheck $(have staticcheck))"
fi
if f=$(marker Cargo.toml); then
  hint "$f" "rust: cargo build / cargo clippy -- -W dead_code; cargo udeps for unused deps (cargo $(have cargo))"
fi
if f=$(marker pom.xml build.gradle build.gradle.kts); then
  hint "$f" "jvm: IDE 'unused declaration' inspection, or PMD UnusedPrivateMethod/UnusedPrivateField rules"
fi
if f=$(marker '*.csproj' '*.sln'); then
  hint "$f" "dotnet: dotnet build with IDE0051/IDE0052 analyzers enabled (dotnet $(have dotnet))"
fi
if f=$(marker Gemfile '*.rb'); then
  hint "$f" "ruby: debride . (debride $(have debride))"
fi
if f=$(marker composer.json '*.php'); then
  hint "$f" "php: vendor/bin/phpstan analyse (dead-code rules via extensions)"
fi
if f=$(marker '*.sh'); then
  hint "$f" "shell: shellcheck flags unused variables (SC2034) (shellcheck $(have shellcheck))"
fi

echo "all: confirm every hit by grepping code, tests, configs, docs and string dispatch; see references/false-positives.md" >&2
exit 0
