#!/usr/bin/env bash
set -euo pipefail
BASE="${BASE_URL:-http://127.0.0.1:8080}"

echo "GET /healthz"
curl -fsS "$BASE/healthz"; echo

echo "GET /api/greet?name=Docker"
out="$(curl -fsS "$BASE/api/greet?name=Docker")"
echo "$out"
grep -q '"Hello, Docker!"' <<<"$out"

echo "smoke ok"
