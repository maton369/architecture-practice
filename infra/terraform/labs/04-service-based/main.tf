module "lab" {
  source = "../../modules/lab-hosts"

  resource_prefix   = var.resource_prefix
  ami_id            = var.ami_id
  availability_zone = var.availability_zone
  nodes             = local.nodes
  connections       = local.connections
}
