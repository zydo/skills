#!/usr/bin/env bash
# Build disposable projects with isolated databases, ports and images.
set -euo pipefail
cd "$(dirname "$0")/.."
skill=$PWD
export NEXT_TELEMETRY_DISABLED=1
[[ "$(pnpm --version)" = "$(node -p 'require("./references/versions.json").pnpm')" ]]
[[ "$(node -p 'process.versions.node.split(".")[0]')" = "$(node -p 'require("./references/versions.json").node')" ]]
node --test scripts/test/*.test.mjs
verify() (
  set -euo pipefail
  local work name
  work=$(mktemp -d)
  name="mws-$(node -p 'crypto.randomUUID()')"
  export COMPOSE_PROJECT_NAME=$name DB_PORT=0 SMOKE_NETWORK=bridge
  unset DATABASE_URL
  # Invoked by the subshell EXIT trap.
  # shellcheck disable=SC2329
  cleanup(){
    if [[ -f "$work/app/docker-compose.yml" ]]; then
      docker compose -f "$work/app/docker-compose.yml" down -v
    fi
    docker image rm "$name" >/dev/null 2>&1 || true
    rm -rf "$work"
  }
  trap cleanup EXIT
  node "$skill/scripts/scaffold.mjs" "$work/app" "$@"
  cd "$work/app"
  pnpm install
  pnpm format >/dev/null
  pnpm install --frozen-lockfile
  node "$skill/scripts/audit.mjs" . --deep
  if [[ -f docker-compose.yml ]]; then
    docker compose up -d --wait
    DATABASE_URL="postgresql://postgres:postgres@$(docker compose port db 5432)/app_test"
    export DATABASE_URL
    pnpm exec drizzle-kit generate
  fi
  pnpm typecheck
  pnpm lint
  pnpm test
  if [[ -f docker-compose.yml ]]; then pnpm migrate; fi
  pnpm build
  docker build -t "$name" .
  if [[ -f docker-compose.yml ]]; then
    export SMOKE_NETWORK="${name}_default" DATABASE_URL=postgresql://postgres:postgres@db:5432/app_test
  fi
  bash scripts/smoke.sh "$name"
  echo "Verified $*"
)
if (( $# == 0 )); then set -- lite standard lite-jobs production-email; fi
for profile in "$@"; do
  case "$profile" in
    lite|standard) verify --profile "$profile" ;;
    lite-jobs) verify --profile lite --jobs ;;
    production-email) verify --profile production --email ;;
    *) echo "Unknown verification profile: $profile" >&2; exit 2 ;;
  esac
done
