output "resource_group" {
  description = "Name of the created resource group."
  value       = azurerm_resource_group.this.name
}

output "cluster_name" {
  description = "Name of the AKS cluster."
  value       = azurerm_kubernetes_cluster.this.name
}

output "cluster_fqdn" {
  description = "Public FQDN of the cluster's API server."
  value       = azurerm_kubernetes_cluster.this.fqdn
}

output "kube_config" {
  description = "Raw kubeconfig for the cluster (feed to `kubectl --kubeconfig`)."
  value       = azurerm_kubernetes_cluster.this.kube_config_raw
  sensitive   = true
}
