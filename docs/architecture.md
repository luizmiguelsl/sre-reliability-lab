# Design notes

## Architecture

```mermaid
flowchart LR
    R[Reviewer browser] -->|localhost:8083| A[Python work API]
    T[2 req/s synthetic traffic] -->|/work| A
    F[Manual bounded fault scenario] -->|/work + lab header| A
    P[Prometheus] -->|scrape /metrics every 5s| A
    G[Grafana] -->|PromQL| P
    R -->|localhost:3000| G
    R -->|localhost:9090| P
    P --> V[(Local TSDB volume)]
```

Each component runs in an independent Compose service, linked by service DNS.
The API is dependency-free, non-root, read-only and exposes fixed metric labels.
The simulation is deliberately limited to one toy dependency represented by a
controlled status or delay. User requests, external traffic, AWS resources
and production systems are not involved.

## Decisions and trade-offs

- **Request-based availability:** HTTP 200 counts as good, while intentional
  503 and disconnected work clients count as bad. Health and scrape requests,
  rejected lab headers, and unknown paths do not dilute the work denominator.
  Requests that never reach the handler are invisible; target-down detection
  is separate. A real service needs an external synthetic probe and edge
  instrumentation. Don't claim end-to-end availability on application metrics alone.
- **Latency:** one fixed histogram covers work handler duration. The 300ms
  bucket gives an exact threshold count; p95 from bucket interpolation is an
  estimate. This is server-side duration, not end-to-end client latency.
- **Cardinality:** two outcome labels, no dynamic URLs, IDs, keys or personal
  attributes. Static route design avoids the cardinality trap.
- **Alerting:** long-window burn alerts approximate an operational policy;
  minimum scrape samples and traffic guard against a newly started demo.
  Accelerated rules intentionally run on short intervals to make the example
  observable during review. No external paging channel is configured.
- **Isolation:** all published ports bind to loopback; no cloud credentials,
  Docker socket mounts, privileged containers, or external telemetry. Grafana
  anonymous access is local demo viewer only. Do not expose this stack publicly.
- **Data:** both metrics storage and Grafana state are local named volumes.
  31-day retention and a storage-size cap are practical limits. The observed
  30-day panel cannot represent a full window until enough samples exist.
- **Production next steps:** use a vetted production web framework, an external
  probe, TLS and authentication, separate fault injector and service, workload
  resource instrumentation and actual user-facing SLOs; scale the API in K8s,
  use persistent HA metrics and Alertmanager, and review image digests/SBOMs.
  No production hardening or HA is claimed.
