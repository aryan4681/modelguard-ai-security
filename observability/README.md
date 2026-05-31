# Observability

ModelGuard is instrumented with **OpenTelemetry traces** and **Prometheus metrics**.
The local stack (docker compose) ships Jaeger, Prometheus, and Grafana.

```bash
docker compose up --build
```

| UI | URL | Shows |
|----|-----|-------|
| Grafana    | http://localhost:3000  | "ModelGuard — Scan Performance & Security" dashboard (p95/p99 latency, throughput, verdict mix) |
| Jaeger     | http://localhost:16686 | Distributed traces spanning **gateway → scanner** |
| Prometheus | http://localhost:9090  | Raw metrics and target health |

## Distributed tracing

Each upload starts a `scan.enqueue` span in the gateway. The trace context is
injected into the job that travels through Redis (`carrier` field), and the
scanner extracts it to open a child `scan` span. The result is a single trace
that crosses the queue boundary — visible end-to-end in Jaeger.

## Metrics

- `gateway_request_duration_seconds` — HTTP latency histogram (by route/status)
- `gateway_uploads_total` — uploads accepted/errored
- `scanner_scan_duration_seconds` — pickle scan latency histogram (by verdict)
- `scanner_scans_total` — models scanned (by verdict)

## SLO

> **99% of model scans complete in under 250 ms** (measured at the scanner via
> `scanner_scan_duration_seconds`), and the gateway's `create_scan` endpoint
> serves a **p95 under 100 ms**.

The p99 query powering the SLO:

```promql
histogram_quantile(0.99, sum(rate(scanner_scan_duration_seconds_bucket[5m])) by (le))
```

Static pickle analysis is CPU-light, so scans land well inside this budget; the
SLO mainly guards against regressions (e.g. an accidental model load) and queue
backpressure, which is mitigated by scaling `scanner.replicas`.
