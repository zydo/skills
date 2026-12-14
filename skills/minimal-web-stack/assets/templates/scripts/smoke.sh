#!/usr/bin/env bash
# Use host networking in Linux CI or pass an isolated Compose network.
set -euo pipefail
image=${1:?supply a local image}
name="smoke-$(node -p 'crypto.randomUUID()')"
cleanup() {
  docker rm -f "$name-web" "$name-worker" >/dev/null 2>&1 || true
}
trap cleanup EXIT
run() { docker run --network "${SMOKE_NETWORK:-host}" -e DATABASE_URL "$@"; }
# if db
[[ "$DATABASE_URL" = */*_test ]] || exit 2
run --rm "$image" node dist/migrate.mjs
# endif
run -d --name "$name-web" "$image"
docker exec "$name-web" node -e '
  (async()=>{for(let i=0;i<30;i++){
    const r=await fetch("http://127.0.0.1:3000/api/health").catch(()=>null);
    if(r?.ok && (await r.json()).ok)return;
    await new Promise(resolve=>setTimeout(resolve,500));
  }throw Error("Web health probe failed")})()'
# if jobs
worker_env=()
# if email
worker_env=(-e RESEND_API_KEY=test -e EMAIL_FROM=test@example.com)
# endif
run -d --name "$name-worker" "${worker_env[@]}" "$image" node dist/worker.mjs
for _ in {1..30}; do
  if docker logs "$name-worker" 2>&1 | grep -F 'worker: started' >/dev/null; then break; fi
  sleep 1
done
docker logs "$name-worker" 2>&1 | grep -F 'worker: started' >/dev/null
docker stop -t 120 "$name-worker"
docker logs "$name-worker" 2>&1 | grep -F 'worker: drained, exiting' >/dev/null
# endif
