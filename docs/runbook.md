# Runbook

## The alert I would add first: "service unhealthy or crash-looping"

Page when **either** is true:

- `/healthz` fails for 2 consecutive minutes, or
- the container restarted more than 3 times in 10 minutes.

**Why this one:** `restart: unless-stopped` hides short crashes from users, which is good, but it also hides a crash loop from us. The restart count is the signal that something is wrong even while the service looks mostly up. A sustained failing health check means users are actually affected.

A second alert, as a ticket and not a page: 5xx responses above 1% of requests for 10 minutes (from the JSON logs, or from metrics once they exist).

## When it fires

1. What state is it in?
   ```bash
   docker compose ps
   docker inspect -f 'restarts={{.RestartCount}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' $(docker compose ps -q app)
   ```
2. What did it say before it died?
   ```bash
   docker compose logs --tail 100 app
   ```
3. Read the exit code:
   - `137` with `oom=true`: it hit the 128 MB limit. Raise `mem_limit` or find the leak.
   - `137` with `oom=false`: something killed it (`docker kill`, host pressure).
   - `1`: the app crashed; the traceback is in the logs.
   - `0`: someone stopped it on purpose.
4. Hung but alive (health says `unhealthy`, restart count not rising): `docker compose restart app`.
5. Started after a change? Go back to the last good commit and run `make up`.
6. Confirm: `make smoke`.
