# Runbook: availability burn or high latency

**Scope:** synthetic local lab only. This is a practice scenario, not a report
of a real client incident or past employment.

## First five minutes

1. Open the [dashboard](http://localhost:3000/d/sre-reliability) and
   [Prometheus alerts](http://localhost:9090/alerts). Establish whether error
   burn, latency, traffic or scrape availability changed first.
2. Inspect container state: `docker compose ps`. If target is down,
   check API logs and health first; the absence of request metrics is not
   evidence of healthy service.
3. Inspect slow/error request logs: `docker compose logs --tail=40 api`.
   Verify actual HTTP response: `curl -i http://localhost:8083/work`.
4. Compare the error ratio with the 1m target, and examine p95 and the latency
   objective. Avoid inferring client impact from latency percentiles alone.

## Mitigate and verify

- If this is a synthetic fault scenario, stop its foreground load command
  with Ctrl+C, or wait for its bounded duration. No state/config change is
  needed; healthy traffic is always independent.
- If the API container was deliberately stopped, restart only API:
  `docker compose start api`.
- Confirm health and normal work responses, then confirm error burn falls
  and alert clears after the short windows age out (allow up to ~90 seconds).
  Check logs for unexpected recurring errors. The historical budget does not
  reset just because the current health recovered.

## Debrief template

| Field | Evidence to capture |
|---|---|
| Summary | Which synthetic signal breached the objective? |
| Detection | First alert / UTC timestamp |
| Impact | Number of failed/slow synthetic requests and observed duration |
| Cause | Explicitly selected injected fault or stopped container |
| Mitigation | Scenario stopped; service recovered |
| Verification | HTTP check, traffic and alert status |
| Prevention | Production equivalent: retries/timeout policy, upstream monitoring, release rollback or resilience test |

Use actual timestamps and counters from a run. Do not invent incident
durations or production figures.
