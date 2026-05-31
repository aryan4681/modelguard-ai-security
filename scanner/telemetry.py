"""Observability setup for the scanner: Prometheus metrics + OpenTelemetry traces.

Both are optional and degrade gracefully:
  - metrics always work (served on METRICS_PORT)
  - tracing activates only when OTEL_EXPORTER_OTLP_ENDPOINT is set, otherwise the
    tracer is a no-op so the worker runs fine without a collector.
"""
from __future__ import annotations

import os

from prometheus_client import Counter, Histogram, start_http_server

# scanner_scan_duration_seconds powers the p95/p99 latency panels in Grafana.
SCAN_DURATION = Histogram(
    "scanner_scan_duration_seconds",
    "Time to statically scan one model, by verdict.",
    ["verdict"],
    buckets=(0.0005, 0.001, 0.0025, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0),
)
SCANS_TOTAL = Counter(
    "scanner_scans_total",
    "Total models scanned, by verdict.",
    ["verdict"],
)
QUEUE_WAIT = Histogram(
    "scanner_queue_wait_seconds",
    "Time a job waited in the queue before a worker picked it up.",
)


def start_metrics_server() -> None:
    port = int(os.getenv("METRICS_PORT", "9100"))
    start_http_server(port)
    print(f"[scanner] metrics on :{port}/metrics", flush=True)


def init_tracing():
    """Return (tracer, extract_fn). extract_fn turns a carrier dict into a context."""
    endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "")
    if not endpoint:
        from opentelemetry import trace
        return trace.get_tracer("modelguard/scanner"), (lambda _carrier: None)

    from opentelemetry import trace
    from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor
    from opentelemetry.trace.propagation.tracecontext import (
        TraceContextTextMapPropagator,
    )

    provider = TracerProvider(resource=Resource.create({"service.name": "scanner"}))
    provider.add_span_processor(
        BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint, insecure=True))
    )
    trace.set_tracer_provider(provider)

    propagator = TraceContextTextMapPropagator()
    return trace.get_tracer("modelguard/scanner"), (
        lambda carrier: propagator.extract(carrier=carrier or {})
    )
