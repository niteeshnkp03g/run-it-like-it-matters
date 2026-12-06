#!/usr/bin/env bash
# Kills the container with SIGKILL (like a crash or OOM kill) and checks that Docker restarts it.
set -euo pipefail
cid="$(docker compose ps -q app)"
[ -n "$cid" ] || { echo "app is not running; run 'make up' first"; exit 1; }

before="$(docker inspect -f '{{.RestartCount}}' "$cid")"
echo "restart count before: $before"
echo "killing container with SIGKILL..."
docker kill "$cid" >/dev/null

echo "waiting for Docker to restart it..."
for _ in $(seq 1 30); do
  [ "$(docker inspect -f '{{.RestartCount}}' "$cid")" -gt "$before" ] && break
  sleep 1
done
echo "waiting for the health check to pass..."
for _ in $(seq 1 30); do
  [ "$(docker inspect -f '{{.State.Health.Status}}' "$cid")" = "healthy" ] && break
  sleep 1
done

after="$(docker inspect -f '{{.RestartCount}}' "$cid")"
status="$(docker inspect -f '{{.State.Health.Status}}' "$cid")"
echo "restart count after: $after, health: $status"
[ "$after" -gt "$before" ] && [ "$status" = "healthy" ] || { echo "FAIL: did not recover"; exit 1; }
curl -fsS http://127.0.0.1:8080/healthz; echo
echo "recovered by itself"
