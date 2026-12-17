#!/bin/sh
# Detect the languages and CI present in a repository and print the
# dead-code, dependency, vulnerability, duplication, secret and workflow
# tools that fit, noting which are installed.
#
# Usage: tool_hints.sh [REPO_ROOT]   (default: current directory)
#
# Suggests only: never installs or runs the tools. Output lines are
# `file:line: message` (the marker file that revealed the language, line 1;
# `.:1:` for checks that apply to any repository). Exits 0 always.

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
  hint "$f" "python dead code: vulture . --min-confidence 60 (unused classes/functions only reach 60%) (vulture $(have vulture)); ruff check --select F401,F811,F841 . (ruff $(have ruff))"
  hint "$f" "python deps: deptry . (declared-but-unused, used-but-undeclared) (deptry $(have deptry)); lock in step: uv lock --check / poetry check --lock / pip-compile --dry-run; vulns: pip-audit (pip-audit $(have pip-audit))"
fi
if f=$(marker tsconfig.json package.json '*.ts' '*.js'); then
  hint "$f" "js/ts dead code and deps: npx knip (unused files, exports, dependencies, unlisted imports); npx ts-prune for TS exports (npx $(have npx))"
  hint "$f" "js/ts lock in step: npm ci --dry-run / pnpm install --frozen-lockfile --lockfile-only / yarn install --immutable; vulns: npm audit --omit=dev / pnpm audit"
fi
if f=$(marker go.mod); then
  hint "$f" "go dead code: deadcode ./... (deadcode $(have deadcode)); staticcheck -checks U1000 ./... (staticcheck $(have staticcheck))"
  hint "$f" "go deps: go mod tidy -diff (unused or missing requirements, go.sum in step); vulns: govulncheck ./... (govulncheck $(have govulncheck))"
fi
if f=$(marker Cargo.toml); then
  hint "$f" "rust dead code: cargo clippy -- -W dead_code (cargo $(have cargo))"
  hint "$f" "rust deps: cargo machete or cargo udeps (unused crates); lock in step: cargo metadata --locked; vulns: cargo audit (cargo-audit $(have cargo-audit))"
fi
if f=$(marker pom.xml build.gradle build.gradle.kts); then
  hint "$f" "jvm: IDE 'unused declaration' inspection, or PMD UnusedPrivateMethod/UnusedPrivateField rules; deps: mvn dependency:analyze / gradle buildHealth (dependency-analysis plugin)"
fi
if f=$(marker '*.csproj' '*.sln'); then
  hint "$f" "dotnet: dotnet build with IDE0051/IDE0052 analyzers enabled; vulns: dotnet list package --vulnerable (dotnet $(have dotnet))"
fi
if f=$(marker Gemfile '*.rb'); then
  hint "$f" "ruby: debride . (debride $(have debride)); vulns: bundle-audit check --update (bundle-audit $(have bundle-audit))"
fi
if f=$(marker composer.json '*.php'); then
  hint "$f" "php: vendor/bin/phpstan analyse (dead-code rules via extensions); deps: composer-unused; vulns: composer audit"
fi
if f=$(marker '*.sh'); then
  hint "$f" "shell: shellcheck flags unused variables (SC2034) (shellcheck $(have shellcheck))"
fi
if f=$(marker .github/workflows/*.yml .github/workflows/*.yaml action.yml action.yaml); then
  hint "$f" "ci: zizmor . (workflow security) (zizmor $(have zizmor)); actionlint (actionlint $(have actionlint)); scripts/ci_hardening.py for a stdlib first pass"
fi

hint . "any language, vulns from lockfiles: osv-scanner scan -r . (osv-scanner $(have osv-scanner))"
hint . "any language, duplicated code: npx jscpd --min-lines 10 --ignore '**/node_modules/**,**/vendor/**' . (npx $(have npx))"
hint . "any language, secrets in tree and history: gitleaks git --redact . (gitleaks $(have gitleaks)); trufflehog git file://. --only-verified (trufflehog $(have trufflehog))"

echo "all: confirm every hit by grepping code, tests, configs, docs and string dispatch; see references/false-positives.md" >&2
exit 0
