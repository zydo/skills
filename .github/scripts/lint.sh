#!/usr/bin/env bash
# Linux x86-64 CI tools. Verify release artifacts before extracting them.
set -euo pipefail
cd "$(dirname "$0")/../.."
tools=$(mktemp -d)
trap 'rm -rf "$tools"' EXIT
install_tool() {
  local url=$1 sha=$2 tool=$3
  curl --fail --silent --show-error --location --retry 3 --max-time 45 "$url" -o "$tools/$tool.tgz"
  echo "$sha  $tools/$tool.tgz" | sha256sum --check
  tar -C "$tools" -xzf "$tools/$tool.tgz" "$tool"
}
install_tool https://github.com/rhysd/actionlint/releases/download/v1.7.12/actionlint_1.7.12_linux_amd64.tar.gz \
  8aca8db96f1b94770f1b0d72b6dddcb1ebb8123cb3712530b08cc387b349a3d8 actionlint
install_tool https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_linux_x64.tar.gz \
  551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb gitleaks
"$tools/gitleaks" git --redact --no-banner .
"$tools/actionlint"
git ls-files -z '*.sh' | xargs -0 shellcheck
ruff check --isolated --select E4,E7,E9,F --target-version py311 .github/scripts skills
