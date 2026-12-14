mock_provider "aws" {}

variables {
  resource_prefix   = "arch-test"
  ami_id            = "ami-0123456789abcdef0"
  availability_zone = "ap-northeast-1a"
  nodes             = {
    edge     = { data_disk = false }
    tenant-a = { data_disk = true }
    tenant-b = { data_disk = true }
  }
  connections = {
    edge-a = { source = "edge", target = "tenant-a", port = 8080 }
    edge-b = { source = "edge", target = "tenant-b", port = 8080 }
  }
}

run "silo_has_no_tenant_to_tenant_rule" {
  command = plan
  assert {
    condition = alltrue([
      for rule in values(aws_vpc_security_group_ingress_rule.application) : rule.from_port == 8080 && rule.to_port == 8080 && rule.cidr_ipv4 == null && rule.cidr_ipv6 == null
    ]) && length(aws_vpc_security_group_ingress_rule.application) == 2
    error_message = "Silo ingress must be only the two SG-bound private edges."
  }
  assert {
    condition     = length(aws_ebs_volume.data) == 2 && length(aws_volume_attachment.data) == 2
    error_message = "Each tenant needs its own data disk and attachment."
  }
  assert {
    condition = alltrue([
      for instance in values(aws_instance.node) : instance.metadata_options[0].http_tokens == "required" && instance.metadata_options[0].http_put_response_hop_limit == 1 && instance.root_block_device[0].encrypted && instance.credit_specification[0].cpu_credits == "standard"
    ]) && alltrue([for disk in values(aws_ebs_volume.data) : disk.encrypted])
    error_message = "IMDSv2, encrypted disks and no unlimited CPU credits are required."
  }
}

run "reject_nonexistent_target" {
  command = plan
  variables {
    connections = {
      invalid = { source = "edge", target = "missing", port = 8080 }
    }
  }
  expect_failures = [var.connections]
}
