variable "aws_account_id" {
  description = "Approved learning account ID. Credentials are supplied outside Terraform."
  type        = string
  validation {
    condition     = can(regex("^[0-9]{12}$", var.aws_account_id))
    error_message = "Use a 12-digit learning account ID."
  }
}

variable "resource_prefix" {
  description = "Unique name prefix for this independent lab state."
  type        = string
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,19}$", var.resource_prefix))
    error_message = "Use 3-20 lowercase letters, digits or hyphens, beginning with a letter."
  }
}

variable "ami_id" {
  description = "Reviewed Tokyo arm64 AMI with Docker and SSM Agent already installed. No bootstrap is executed here."
  type        = string
  validation {
    condition     = can(regex("^ami-[a-f0-9]{8,17}$", var.ami_id))
    error_message = "Supply a reviewed AMI ID."
  }
}

variable "availability_zone" {
  description = "One Tokyo AZ for this disposable lab; this is not an HA topology."
  type        = string
  validation {
    condition     = can(regex("^ap-northeast-1[a-d]$", var.availability_zone))
    error_message = "Use a Tokyo availability zone."
  }
}
