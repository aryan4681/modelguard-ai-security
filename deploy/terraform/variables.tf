variable "resource_group_name" {
  description = "Azure resource group to create for ModelGuard."
  type        = string
  default     = "modelguard-rg"
}

variable "location" {
  description = "Azure region."
  type        = string
  default     = "eastus"
}

variable "cluster_name" {
  description = "AKS cluster name (also used as the DNS prefix)."
  type        = string
  default     = "modelguard-aks"
}

variable "node_count" {
  description = "Number of nodes in the default pool."
  type        = number
  default     = 2
}

variable "vm_size" {
  description = "VM size for the default node pool. B-series keeps free-trial spend low."
  type        = string
  default     = "Standard_B2s"
}
