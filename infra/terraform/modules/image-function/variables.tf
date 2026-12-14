variable "resource_prefix" {
  description = "Unique function and log prefix."
  type        = string
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,19}$", var.resource_prefix))
    error_message = "Use a short lowercase resource prefix."
  }
}

variable "bucket_name" {
  description = "Globally unique private bucket name for synthetic input/output only."
  type        = string
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{1,61}[a-z0-9]$", var.bucket_name))
    error_message = "Use a valid lowercase S3 bucket name without dots."
  }
}

variable "package_path" {
  description = "Future Go arm64 Lambda ZIP; this module does not build application code."
  type        = string
  validation {
    condition     = endswith(var.package_path, ".zip")
    error_message = "Supply a ZIP artifact path."
  }
}

variable "package_sha256_base64" {
  description = "Base64 SHA256 of the reviewed ZIP artifact."
  type        = string
  validation {
    condition     = can(regex("^[A-Za-z0-9+/]{43}=$", var.package_sha256_base64))
    error_message = "Supply a base64-encoded SHA256 digest."
  }
}
