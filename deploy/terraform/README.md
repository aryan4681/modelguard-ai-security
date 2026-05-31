# Terraform — Azure AKS (cloud-ready, not applied)

This module provisions a managed Kubernetes cluster (AKS) to run ModelGuard in
the cloud. It is **written and validated but intentionally not applied** — the
project runs locally on `kind` at no cost. Standing up real infrastructure is a
single `apply` away when you want a public deployment (Azure free-trial credits
cover a small `Standard_B2s` cluster).

## Stand up the cluster

```bash
az login                       # authenticate to Azure

terraform init
terraform plan                 # review what will be created
terraform apply                # create resource group + AKS cluster

# point kubectl at the new cluster
terraform output -raw kube_config > ~/.kube/modelguard-aks
export KUBECONFIG=~/.kube/modelguard-aks

# deploy the app (images would be pushed to ACR / a registry first)
helm install mg ../helm/modelguard
```

## Tear down

```bash
terraform destroy
```

## Why Azure / AKS

AKS is a well-supported managed-Kubernetes service with free-trial credits that
cover a small cluster for experimentation. Swapping to EKS/GKE would only mean a
different provider block and cluster resource; the Helm chart is cloud-agnostic
and unchanged.
