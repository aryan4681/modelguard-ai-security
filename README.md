# 🛡 ModelGuard

**Scans machine-learning model files for malicious code — before anyone loads them.**

ML models are shipped as Python **pickle** files, and pickle can execute arbitrary
code on load (`__reduce__` → `os.system(...)`). ModelGuard statically analyzes a
model's pickle opcodes and flags these payloads **without ever executing it**. 

![ModelGuard demo](docs/demo.gif)

## How it works

```
React UI ──upload──► Go Gateway ──enqueue──► Redis ──► Python Scanner
   ▲                     │                                  │
   └──── results ────────┴──────────► Postgres ◄────────────┘
        OpenTelemetry traces span the whole path as one distributed trace
```

Upload a model → the gateway enqueues a scan → a worker walks the pickle bytecode →
you get a verdict naming the exact dangerous call (e.g. `posix.system` via `REDUCE`).

## Run it

```bash
docker compose up --build          # app + Jaeger + Prometheus + Grafana
python3 samples/generate_malicious_model.py   # makes clean + malicious samples
open http://localhost:8088         # drag the .pkl files in
```

Clean model → 🟢 clean. Malicious models → 🔴 with the offending opcode highlighted.

Kubernetes (kind + Helm): see [`deploy/README.md`](deploy/README.md).
Observability (p95/p99, traces, SLO): see [`observability/README.md`](observability/README.md).

## Stack

Go · Python · TypeScript/React · Redis · PostgreSQL · Kubernetes (Helm) ·
OpenTelemetry · Prometheus · Grafana · GitHub Actions · Terraform (Azure AKS)

| Layer | Tech |
|-------|------|
| Frontend | React + TypeScript (Vite), nginx |
| Gateway | Go (chi, pgx, go-redis) — `gateway/` |
| Scanner | Python (`pickletools`) — `scanner/` |
| Queue / DB | Redis · PostgreSQL |
| Deploy | Kubernetes (`deploy/helm/`), `kind`, Terraform AKS (`deploy/terraform/`) |
| Observability | OpenTelemetry → Jaeger; Prometheus → Grafana |

## Tests

```bash
cd gateway && go test ./...   #  Go
pytest scanner/tests          #  detector (all pickle protocols)
cd web && npm run build       #  TypeScript type-check + build
```

CI runs these plus image builds and `helm lint` on every push/PR.

## License

MIT
