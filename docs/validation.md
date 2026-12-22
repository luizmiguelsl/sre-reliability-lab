# Validation status

Verified on 2026-12-22 in an isolated Linux AMD64 environment.

| Check | Outcome |
|---|---|
| Python application unit and actual loopback HTTP integration tests | PASS, 5 tests: status, fault controls, histogram, health/metrics exclusions |
| Real load-generator CLI against HTTP API | PASS, 10 healthy 200 responses, 10 injected 503s, 4 slow 200 responses (~650ms), zero transport failures; all 24 observations reconciled |
| Compose configuration schema | PASS, official Docker Compose v5.8.1 standalone `config --quiet`, checksum verified |
| Compose services and host bindings | PASS, 4 services; all published ports resolved to loopback (8083 / 9090 / 3000) |
| Prometheus rule syntax | PASS, all 11 rules using checksum-verified official Prometheus v3.17.0 promtool |
| Prometheus unit-test fixtures | PASS, healthy/error/latency, target down, no traffic and fast-burn warmup/production threshold cases |
| Native end-to-end Prometheus plus API | PASS, real target scrape UP, healthy request counter rate observed, bounded HTTP 503 scenario caused `LabDemoBurn` to fire and healthy traffic cleared the alert |
| YAML / dashboard JSON | PASS, all configs parsed; eight unique panel IDs with local datasource reference |
| Docker build and `docker compose up -d` | PASS on macOS ARM64, Docker Engine 29.10.2 and Compose 5.8.1: built images, started all four healthy services, verified smoke checks, and stopped stack |
| Grafana runtime/provisioning and UI rendering | PASS for Grafana runtime and provisioned dashboard API; visual rendering in a browser not checked |
| Apple Silicon Docker Desktop | PASS, native ARM64 Docker Desktop stack and all five smoke checks |
| GitHub hosted CI | NOT RUN; workflow provided for a future push |

Native verification is separate from a Docker launch: Prometheus and the
application ran as ephemeral local processes with real HTTP scrapes, real
PromQL, and the exact repository rule file. The target/config paths were
adapted for temporary loopback ports; no telemetry or cloud services were
contacted. Separately, the macOS Compose startup and dashboard provisioning were verified as recorded above; the native alert failure/recovery test was not repeated in Docker.

## Before publication

1. Review source, documentation, terms of any intended repository license.
2. ARM64 Compose smoke test completed; repeat on an AMD64 Docker-enabled host or CI if required.
3. Open the provisioned Grafana dashboard and exercise the two scenarios in
   the README. Check alert firing/clearing and screenshot only synthetic data.
4. The ARM64 stack was stopped. Review for secrets and employer data before publishing; confirm GitHub CI actually passes.

Image and CLI releases were checked against official upstream releases and
Docker Hub tag lists. Downloaded verification binaries are not included
in this source package.
