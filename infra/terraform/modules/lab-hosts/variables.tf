variable "resource_prefix" {
  description = "Unique name prefix for resources in one lab."
  type        = string
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,19}$", var.resource_prefix))
    error_message = "Use a short lowercase resource prefix."
  }
}

variable "ami_id" {
  description = "Pre-reviewed arm64 AMI with Docker and SSM Agent."
  type        = string
  validation {
    condition     = can(regex("^ami-[a-f0-9]{8,17}$", var.ami_id))
    error_message = "An AMI ID is required."
  }
}

variable "availability_zone" {
  description = "Tokyo AZ for all nodes in this non-HA lab."
  type        = string
  validation {
    condition     = can(regex("^ap-northeast-1[a-d]$", var.availability_zone))
    error_message = "Use a Tokyo availability zone."
  }
}

variable "nodes" {
  description = "Runtime groups and their exclusive data disks. No node mounts another node's disk."
  type        = map(object({
    data_disk = bool
  }))
  validation {
    condition     = length(var.nodes) >= 1 && length(var.nodes) <= 5 && alltrue([for name in keys(var.nodes) : can(regex("^[a-z][a-z0-9-]{0,19}$", name))])
    error_message = "Use 1-5 named runtime groups."
  }
}

variable "connections" {
  description = "Directed allowed TCP edges; this is the complete application network contract."
  type        = map(object({
    source = string
    target = string
    port   = number
  }))
  validation {
    condition = alltrue([
      for edge in values(var.connections) :
      contains(keys(var.nodes), edge.source) && contains(keys(var.nodes), edge.target) && edge.source != edge.target && edge.port >= 1 && edge.port <= 65535 && floor(edge.port) == edge.port
    ])
    error_message = "Edges must reference existing distinct nodes and a valid TCP port."
  }
}
