resource "aws_vpc" "lab" {
  cidr_block           = "10.77.0.0/24"
  enable_dns_support   = true
  enable_dns_hostnames = true
  tags                 = { Name = var.resource_prefix }
}

resource "aws_subnet" "lab" {
  vpc_id                  = aws_vpc.lab.id
  cidr_block              = "10.77.0.0/24"
  availability_zone       = var.availability_zone
  map_public_ip_on_launch = false
  tags                    = { Name = var.resource_prefix }
}

# Outbound HTTPS reaches SSM without a NAT Gateway or paid interface endpoints.
# Public IPv4 addresses incur charges; no public ingress rule is created.
resource "aws_internet_gateway" "lab" {
  vpc_id = aws_vpc.lab.id
  tags   = { Name = var.resource_prefix }
}

resource "aws_route_table" "lab" {
  vpc_id = aws_vpc.lab.id
  tags   = { Name = var.resource_prefix }
}

resource "aws_route" "outbound" {
  route_table_id         = aws_route_table.lab.id
  destination_cidr_block = "0.0.0.0/0"
  gateway_id             = aws_internet_gateway.lab.id
}

resource "aws_route_table_association" "lab" {
  subnet_id      = aws_subnet.lab.id
  route_table_id = aws_route_table.lab.id
}

resource "aws_security_group" "node" {
  for_each    = var.nodes
  name_prefix = "${var.resource_prefix}-${each.key}-"
  description = "Explicit private application edges; SSM only for operator access"
  vpc_id      = aws_vpc.lab.id
  tags        = { Name = "${var.resource_prefix}-${each.key}" }
}

resource "aws_vpc_security_group_ingress_rule" "application" {
  for_each                     = var.connections
  security_group_id            = aws_security_group.node[each.value.target].id
  referenced_security_group_id = aws_security_group.node[each.value.source].id
  ip_protocol                  = "tcp"
  from_port                    = each.value.port
  to_port                      = each.value.port
  description                  = each.key
}

resource "aws_vpc_security_group_egress_rule" "application" {
  for_each                     = var.connections
  security_group_id            = aws_security_group.node[each.value.source].id
  referenced_security_group_id = aws_security_group.node[each.value.target].id
  ip_protocol                  = "tcp"
  from_port                    = each.value.port
  to_port                      = each.value.port
  description                  = each.key
}

resource "aws_vpc_security_group_egress_rule" "ssm_https" {
  for_each          = var.nodes
  security_group_id = aws_security_group.node[each.key].id
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
  description       = "Outbound HTTPS for SSM; application external APIs remain out of scope"
}

resource "aws_iam_role" "ssm" {
  name_prefix        = "${var.resource_prefix}-"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRole"
      Principal = { Service = "ec2.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy_attachment" "ssm" {
  role       = aws_iam_role.ssm.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_instance_profile" "ssm" {
  name_prefix = "${var.resource_prefix}-"
  role        = aws_iam_role.ssm.name
}

resource "aws_instance" "node" {
  for_each                    = var.nodes
  ami                         = var.ami_id
  instance_type               = "t4g.small"
  subnet_id                   = aws_subnet.lab.id
  associate_public_ip_address = true
  vpc_security_group_ids      = [aws_security_group.node[each.key].id]
  iam_instance_profile        = aws_iam_instance_profile.ssm.name

  root_block_device {
    volume_type           = "gp3"
    volume_size           = 8
    encrypted             = true
    delete_on_termination = true
  }

  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }

  credit_specification {
    cpu_credits = "standard"
  }

  tags = { Name = "${var.resource_prefix}-${each.key}" }

  depends_on = [aws_iam_role_policy_attachment.ssm, aws_route_table_association.lab, aws_route.outbound]
}

resource "aws_ebs_volume" "data" {
  for_each          = { for name, node in var.nodes : name => node if node.data_disk }
  availability_zone = var.availability_zone
  type              = "gp3"
  size              = 8
  encrypted         = true
  tags              = { Name = "${var.resource_prefix}-${each.key}-data" }
}

resource "aws_volume_attachment" "data" {
  for_each    = aws_ebs_volume.data
  device_name = "/dev/sdf"
  volume_id   = each.value.id
  instance_id = aws_instance.node[each.key].id
}
