variable "name" { type = string }
variable "vpc_id" { type = string }
variable "admin_cidr" { type = string }

# Adopt the automatically created group and remove all default rules.
resource "aws_default_security_group" "this" {
  vpc_id = var.vpc_id
  tags   = { Name = "${var.name}-default-unused" }
}
resource "aws_security_group" "public" {
  name_prefix = "${var.name}-public-"
  description = "Bastion: SSH from one administrator IPv4 only"
  vpc_id      = var.vpc_id
  tags        = { Name = "${var.name}-public-sg" }
}
resource "aws_security_group" "private" {
  name_prefix = "${var.name}-private-"
  description = "Private host: SSH from bastion SG only"
  vpc_id      = var.vpc_id
  tags        = { Name = "${var.name}-private-sg" }
}
resource "aws_vpc_security_group_ingress_rule" "public_ssh" {
  security_group_id = aws_security_group.public.id
  cidr_ipv4         = var.admin_cidr
  ip_protocol       = "tcp"
  from_port         = 22
  to_port           = 22
  description       = "Administrator IPv4 only"
}
resource "aws_vpc_security_group_ingress_rule" "private_ssh" {
  security_group_id            = aws_security_group.private.id
  referenced_security_group_id = aws_security_group.public.id
  ip_protocol                  = "tcp"
  from_port                    = 22
  to_port                      = 22
  description                  = "Bastion only; never a public CIDR"
}
# Outbound Internet is required by the lab; SGs are stateful.
resource "aws_vpc_security_group_egress_rule" "public" {
  security_group_id = aws_security_group.public.id
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "-1"
}
resource "aws_vpc_security_group_egress_rule" "private" {
  security_group_id = aws_security_group.private.id
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "-1"
}
output "public_sg_id" { value = aws_security_group.public.id }
output "private_sg_id" { value = aws_security_group.private.id }
