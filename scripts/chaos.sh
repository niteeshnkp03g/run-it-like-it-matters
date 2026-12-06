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

started_before="$(inspect '{{.State.StartedAt}}')"
echo "started at before: $started_before"
# Kill the server process from the inside, like a crash or OOM kill. `docker kill` would
# not work here: Docker marks that container as manually stopped and never restarts it.
echo "SIGKILL-ing the server process inside the container..."
docker exec "$cid" python -c '
import os, signal
for pid in filter(str.isdigit, os.listdir("/proc")):
    try:
        cmd = open(f"/proc/{pid}/cmdline", "rb").read().split(b"\0")
    except OSError:
        continue
    if b"app.server" in cmd and int(pid) != os.getpid():
        os.kill(int(pid), signal.SIGKILL)
' || true  # this exec dies too (exit 137) once the container's init exits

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
