# Deploying ModelGuard

## Local Kubernetes (kind)

Prerequisites: Docker, `kind`, `kubectl`, `helm`.

```bash
# 1. Create the cluster (maps the web NodePort to localhost:8088)
kind create cluster --name modelguard --config deploy/kind.yaml

# 2. Build the service images and load them into the cluster
for svc in gateway scanner web; do
  docker build -t modelguard/$svc:dev ./$svc
done
kind load docker-image modelguard/gateway:dev modelguard/scanner:dev modelguard/web:dev --name modelguard

# 3. Install the chart
helm install mg deploy/helm/modelguard

# 4. Wait for rollout, then open the app
kubectl rollout status deploy/modelguard-web
open http://localhost:8088
```

Generate sample models and scan them:

```bash
python3 samples/generate_malicious_model.py
# then drag the .pkl files onto http://localhost:8088
```

Tear down:

```bash
kind delete cluster --name modelguard
```

## Notes

- **Scanner scales horizontally** — bump `scanner.replicas` in `values.yaml`; the
  workers pull jobs off the shared Redis queue, so adding replicas adds throughput.
- **Postgres uses ephemeral storage** (`emptyDir`) for the demo. In production this
  would be a managed database (e.g. Azure Database for PostgreSQL) or a StatefulSet
  with a PersistentVolumeClaim. Connection details live in a Secret.
- **Config vs. secrets** — non-sensitive settings are in a ConfigMap
  (`modelguard-config`); the DB password and connection string are in a Secret
  (`modelguard-secrets`).

## Cloud (Azure AKS)

Terraform for a managed AKS cluster lives in `deploy/terraform/`. It is written and
validated but intentionally **not applied** — see that directory's README for the
one command needed to stand up a real cluster on Azure free-trial credits.
