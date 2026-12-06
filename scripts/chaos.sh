#!/usr/bin/env bash
# Kills the container with SIGKILL (like a crash or OOM kill) and checks that Docker restarts it.
set -euo pipefail
cid="$(docker compose ps -q app)"
[ -n "$cid" ] || { echo "app is not running; run 'make up' first"; exit 1; }

inspect() { docker inspect -f "$1" "$cid"; }
fail() {
  echo "FAIL: $1"
  echo "--- container state ---"
  inspect '{{json .State}}' || true
  echo "--- last logs ---"
  docker logs --tail 30 "$cid" 2>&1 || true
  exit 1
}

# Docker applies a restart policy only once a container has been up for ~10 seconds.
# Right after `make up` it may be younger than that, and a kill would be final.
echo "letting the container settle (restart policies need ~10s of uptime)..."
sleep 12

started_before="$(inspect '{{.State.StartedAt}}')"
echo "started at before: $started_before"
echo "killing container with SIGKILL..."
docker kill "$cid" >/dev/null

# Compare start timestamps rather than RestartCount: it is the direct proof that the
# process was started again, and it cannot be read half-updated.
echo "waiting for Docker to restart it..."
restarted=""
for _ in $(seq 1 60); do
  if [ "$(inspect '{{.State.Running}}')" = "true" ] &&
     [ "$(inspect '{{.State.StartedAt}}')" != "$started_before" ]; then
    restarted=yes
    break
  fi
  sleep 1
done
[ -n "$restarted" ] || fail "container was not restarted"

echo "waiting for the health check to pass..."
status=""
for _ in $(seq 1 60); do
  status="$(inspect '{{if .State.Health}}{{.State.Health.Status}}{{end}}')"
  [ "$status" = "healthy" ] && break
  sleep 1
done
[ "$status" = "healthy" ] || fail "not healthy after restart (status: ${status:-none})"

echo "restarts: $(inspect '{{.RestartCount}}'), health: $status"
curl -fsS http://127.0.0.1:8080/healthz || fail "healthz did not answer after restart"
echo
echo "recovered by itself"
