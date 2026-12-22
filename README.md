# SRE Reliability Lab

A reproducible, local SRE demonstration: instrument a tiny HTTP API, observe
traffic, latency and failures, measure a request-based service-level objective,
and run a controlled failure/recovery exercise.

This is an independent portfolio sample, not a production deployment, employer
code or a claim of real-world incidents. No AWS account or credentials required.

## Quick start

Prerequisites: Docker Engine / Docker Desktop with a current Docker Compose plugin (supports `pull_policy: build` and `--wait`).
Images are intended for Linux AMD64 and ARM64 (including Apple Silicon Docker
Desktop). Allow approximately 2 GB of Docker memory and a few GB of disk.
An Internet connection is needed on the first run to pull images.

```sh
docker compose up -d
docker compose ps
```

The stack automatically generates two synthetic healthy requests per second.
Allow roughly 30–60 seconds for initial metric samples and the dashboard.
It exposes everything on loopback only:

| Component | URL |
|---|---|
| Grafana (pre-provisioned, anonymous viewer) | [Golden Signals dashboard](http://localhost:3000/d/sre-reliability) |
| Prometheus | [Targets](http://localhost:9090/targets) · [Alerts](http://localhost:9090/alerts) |
| Toy API | [Work](http://localhost:8083/work) · [Health](http://localhost:8083/healthz) · [Metrics](http://localhost:8083/metrics) |

If a port is occupied, set e.g. `LAB_GRAFANA_PORT=3001 docker compose up -d`
and use that port. `LAB_API_PORT` and `LAB_PROMETHEUS_PORT` work similarly.
No admin login is required for viewing. This local-only viewer setup is
deliberately not an Internet-facing authentication design.

## Review the system in five minutes

1. Start the stack, open the dashboard and confirm traffic/availability.
2. In a separate terminal run this bounded synthetic dependency failure:
   ```sh
   docker compose exec api python tools/load.py --scenario errors --seconds 90 --rps 5
   ```
   Expect the HTTP error ratio to climb, availability to drop, and
   `LabDemoBurn` to become firing within roughly one minute. The exact timing
   depends on scrape/evaluation phase and local hardware.
3. Let the command finish (or Ctrl+C). The healthy traffic keeps running.
   Short-window burn settles and the demo alert clears after window expiry.
4. Try the slow-response scenario instead:
   ```sh
   docker compose exec api python tools/load.py --scenario latency --seconds 90 --rps 5
   ```
   Expect the latency SLI to fall and p95 to rise; `LabDemoLatency` is a
   short-window diagnostic alert. A slow request takes ~650ms; it is not an
   availability failure if it returns 200.
5. Examine [the incident runbook](docs/runbook.md), then compare the capped
   application metrics with actual client-visible response:
   ```sh
   curl -i http://localhost:8083/work
   docker compose logs --tail=30 api
   ```

Faults are only per-request, bounded by the demo load generator; no hidden
state or networking disruption. The API defaults to disabled fault injection
outside this Compose lab. The local API is not a stress-test target or
production-grade server.

## Service-level objectives

| Objective | Definition | Target |
|---|---|---|
| Availability SLI | successful work responses / completed work responses | 99.9% over a rolling 30d |
| Latency SLI | work handler durations ≤300ms / completed work requests | 95% over a rolling 30d |

The latency objective is independent: there is no double-counted combined
error budget. Only availability has short/long-window burn rules. The
dashboard shows short-window latency and availability for diagnosis, not
a completed 30-day compliance report.

For availability, the error budget fraction is `1 - 0.999 = 0.001`.
100,000 observed work requests would allow 100 errors. A 1% error ratio
consumes the budget at 10× the sustainable rate. A 30-day budget multiplied
by request volume is not fixed downtime: this is request-based, not
time-based.

Production-style availability policies are illustrative:

| Alert | Long + short window threshold | Rationale |
|---|---|---|
| Fast burn | 1h AND 5m above 14.4× | about 2% of a 30-day budget in one hour if volume is stable |
| Slow burn | 6h AND 30m above 6× | about 5% of that budget in six hours at stable volume |
| Accelerated demo | 1m AND 30s above 20× | reviewer can observe it without waiting hours |

Long-window policies require scrape coverage and sufficient recent traffic.
The lab uses shortened evaluation intervals and demo alerts, not an on-call
paging integration. No-traffic windows produce missing/undefined ratios
rather than falsely showing 100% availability. A scrape-down rule covers
unobservable service failure; external probes would be necessary for an
actual production SLO.

## Implementation and architecture

- Dependency-free Python API, Prometheus classic histogram and counters.
- Declarative Prometheus configuration, recording rules and alerts.
- Declarative Grafana datasource and dashboard provisioning.
- Non-root application image, no Docker socket or privileged containers,
  read-only application filesystem; fixed metric label cardinality.
- CI workflow includes application tests, Compose config, Prometheus rule
  checks and unit tests, full-stack local smoke check. CI runs after push; this
  repository draft makes no claim of a successful hosted pipeline.

See [architecture and trade-offs](docs/architecture.md) and
[incident runbook](docs/runbook.md).

## Tests

```sh
# No Docker or Python package installation needed for application tests:
python3 -m unittest discover -s tests -v

# Local stack and configuration:
docker compose config --quiet
docker compose up -d --build --wait
python3 tools/smoke.py

# Validate and exercise the real Prometheus rule engine using its image:
docker run --rm -v "$PWD/monitoring/prometheus:/rules:ro" -w /rules \
  --entrypoint /bin/promtool prom/prometheus:v3.17.0 check rules rules.yml
docker run --rm -v "$PWD/monitoring/prometheus:/rules:ro" -w /rules \
  --entrypoint /bin/promtool prom/prometheus:v3.17.0 test rules rules.test.yml
```

The ARM64 Docker Desktop stack and dashboard provisioning were smoke-tested. For the exact scope, including native Prometheus alert tests and outstanding AMD64/browser checks, see [docs/validation.md](docs/validation.md).

## Cleanup

```sh
docker compose down
```

This preserves only the lab's local named volumes. To reset those synthetic
metrics and dashboard state (deletes **this project's** demo volumes):

```sh
docker compose down -v
```

No cloud resources are provisioned.

## References

- [Prometheus metric types](https://prometheus.io/docs/concepts/metric_types/)
- [Prometheus histograms](https://prometheus.io/docs/practices/histograms/)
- [Prometheus alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus rule unit tests](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
- [Grafana provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/)
- [SRE Workbook: alerting on SLOs](https://sre.google/workbook/alerting-on-slos/)

Images use explicit Prometheus/Grafana release tags; Python uses the supported
3.13 slim-bookworm line and follows its patch releases on rebuild. Review image
updates and digests before shipping beyond a throwaway local environment.
