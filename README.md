# Run it like it matters

A tiny HTTP service, packaged so a stranger can run it with one command, and so it comes back by itself if it crashes. Everything is local: no cloud account, no card.

## Run it

You need Docker with Compose v2 (`make` is optional).

```bash
make up          # same as: docker compose up -d --build --wait
```

`--wait` returns only once the container reports **healthy**.

## Is it healthy?

```bash
curl localhost:8080/healthz     # {"status": "ok", "version": "dev", "uptime_s": 12.3}
docker compose ps               # STATUS column shows "(healthy)"
make smoke                      # calls both endpoints and checks the answers
```

Stop it with `make down`. Logs: `make logs` (one JSON line per request).

## Endpoints

| Endpoint | Answer |
|---|---|
| `GET /healthz` | `200 {"status":"ok"}`; `503 {"status":"draining"}` while shutting down |
| `GET /api/greet?name=Ada` | `{"message":"Hello, Ada!"}`; name defaults to `world`; 400 if blank or over 50 characters |

Anything else is a JSON 404, and other HTTP methods are a 405. `/api/greet` also accepts `delay_ms` (0 to 2000) to simulate a slow request.

## How I checked it

- `make test`: 10 unit tests (endpoints, error cases, draining, and that an in-flight request finishes during shutdown). No Docker needed.
- `make smoke`: hits the running container.
- `make chaos`: SIGKILLs the server process inside the container (a simulated crash) and checks that Docker restarts it and it turns healthy again.
- The GitHub Actions workflow runs all of the above on every push.

## What restarts what

| Situation | What happens |
|---|---|
| Process crashes, is OOM-killed or `kill -9`'d | `restart: unless-stopped` brings it back. `make chaos` demonstrates this. |
| `docker stop` / `docker compose down` | SIGTERM: `/healthz` turns 503, new connections are refused, in-flight requests finish, exit code 0 (10 s grace period). |
| Process is alive but hung | The health check marks it **unhealthy**, but plain Compose does not restart unhealthy containers. See "What I'd change". |

## Design notes

- **Standard library only**: no dependencies to install or patch, a small image, a fast build.
- **Locked down**: non-root user, read-only filesystem, all Linux capabilities dropped, `no-new-privileges`, 128 MB memory limit, port bound to `127.0.0.1`.
- **`init: true`** gives the container a tiny init process that forwards signals and reaps zombies.
- **Health check without curl**: the slim image has none, so it uses a small Python script (`app/healthcheck.py`).

## What I'd change with more time

1. **Restart a hung process.** Add an autoheal sidecar, or move to Kubernetes where a liveness probe does this natively.
2. **Updates that drop no requests.** Run two replicas behind a proxy and replace them one at a time (or kind with a `RollingUpdate` of `maxUnavailable: 0` and a readiness probe). The graceful drain already in the service is the piece that makes this safe.
3. **Metrics.** Expose request and error counters so the alert in the runbook can use a real error ratio instead of parsing logs.

## Runbook and alert

See [docs/runbook.md](docs/runbook.md).
