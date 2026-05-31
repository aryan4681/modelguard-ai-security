"""ModelGuard scanner worker.

Consumes scan jobs from a Redis queue, runs the static pickle analysis, and
writes the verdict back to Postgres. Stateless: scale by running more replicas.

Job payload (JSON pushed onto the Redis list ``scan_jobs`` by the gateway):
    {"id": "<uuid>", "filename": "model.pkl", "content_b64": "<base64 bytes>"}
"""
from __future__ import annotations

import base64
import json
import os
import time

import psycopg
import redis

from detector import scan_pickle_bytes
from telemetry import (
    SCAN_DURATION,
    SCANS_TOTAL,
    init_tracing,
    start_metrics_server,
)

_tracer, _extract_ctx = init_tracing()

REDIS_ADDR = os.getenv("REDIS_ADDR", "localhost:6379")
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://modelguard:modelguard@localhost:5432/modelguard")
QUEUE_KEY = os.getenv("QUEUE_KEY", "scan_jobs")


def connect_redis() -> redis.Redis:
    host, _, port = REDIS_ADDR.partition(":")
    return redis.Redis(host=host, port=int(port or 6379), decode_responses=True)


def process_job(db: psycopg.Connection, job: dict) -> None:
    scan_id = job["id"]
    data = base64.b64decode(job["content_b64"])

    # Continue the trace the gateway started (context rides along in the job).
    parent_ctx = _extract_ctx(job.get("carrier"))
    with _tracer.start_as_current_span("scan", context=parent_ctx) as span:
        span.set_attribute("model.filename", job.get("filename", "?"))
        span.set_attribute("model.size_bytes", len(data))

        start = time.perf_counter()
        result = scan_pickle_bytes(data)
        elapsed = time.perf_counter() - start
        elapsed_ms = int(elapsed * 1000)

        span.set_attribute("scan.verdict", result.verdict)
        span.set_attribute("scan.opcode_count", result.opcode_count)
        SCAN_DURATION.labels(verdict=result.verdict).observe(elapsed)
        SCANS_TOTAL.labels(verdict=result.verdict).inc()

    findings = [f.__dict__ for f in result.findings]
    with db.cursor() as cur:
        cur.execute(
            """
            UPDATE scans
               SET status = %s,
                   verdict = %s,
                   findings = %s,
                   opcode_count = %s,
                   scan_ms = %s,
                   scanned_at = now()
             WHERE id = %s
            """,
            ("done", result.verdict, json.dumps(findings),
             result.opcode_count, elapsed_ms, scan_id),
        )
    db.commit()
    print(f"[scanner] {scan_id} {job.get('filename','?')} -> {result.verdict} "
          f"({result.opcode_count} opcodes, {elapsed_ms}ms)", flush=True)


def main() -> None:
    print(f"[scanner] starting; redis={REDIS_ADDR} queue={QUEUE_KEY}", flush=True)
    start_metrics_server()
    r = connect_redis()
    # one long-lived DB connection; reconnect on failure
    while True:
        try:
            with psycopg.connect(DATABASE_URL, autocommit=False) as db:
                print("[scanner] connected to postgres; waiting for jobs", flush=True)
                while True:
                    item = r.blpop(QUEUE_KEY, timeout=5)
                    if item is None:
                        continue
                    _, payload = item
                    try:
                        process_job(db, json.loads(payload))
                    except Exception as exc:  # one bad job shouldn't kill the worker
                        print(f"[scanner] error processing job: {exc}", flush=True)
                        db.rollback()
        except Exception as exc:
            print(f"[scanner] connection error: {exc}; retrying in 2s", flush=True)
            time.sleep(2)


if __name__ == "__main__":
    main()
