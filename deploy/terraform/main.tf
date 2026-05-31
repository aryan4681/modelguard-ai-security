# Managed Kubernetes (AKS) for ModelGuard. The Helm chart in ../helm deploys the
# application onto whatever cluster this provisions.
resource "azurerm_resource_group" "this" {
  name     = var.resource_group_name
  location = var.location
}

resource "azurerm_kubernetes_cluster" "this" {
  name                = var.cluster_name
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  dns_prefix          = var.cluster_name

  default_node_pool {
    name       = "default"
    node_count = var.node_count
    vm_size    = var.vm_size
  }

  # Managed identity avoids storing a service-principal secret.
  identity {
    type = "SystemAssigned"
  }

  tags = {
    project = "modelguard"
  }
}
