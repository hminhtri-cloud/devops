variable "name" { type = string }
variable "vpc_id" { type = string }
variable "admin_cidr" { type = string }
resource "aws_default_security_group" "this" {
  vpc_id = var.vpc_id
  tags   = { Name = "${var.name}-default-unused" }
}
resource "aws_security_group" "public" {
  name_prefix = "${var.name}-public-"
  description = "Bastion: SSH from one admin IPv4"
  vpc_id      = var.vpc_id
  tags        = { Name = "${var.name}-public-sg" }
}
resource "aws_security_group" "private" {
  name_prefix = "${var.name}-private-"
  description = "Private SSH from bastion group only"
  vpc_id      = var.vpc_id
  tags        = { Name = "${var.name}-private-sg" }
}
resource "aws_vpc_security_group_ingress_rule" "public_ssh" {
  security_group_id = aws_security_group.public.id
  cidr_ipv4         = var.admin_cidr
  ip_protocol       = "tcp"
  from_port         = 22
  to_port           = 22
  description       = "Administrator public IPv4 /32 only"
}
resource "aws_vpc_security_group_ingress_rule" "private_ssh" {
  security_group_id            = aws_security_group.private.id
  referenced_security_group_id = aws_security_group.public.id
  ip_protocol                  = "tcp"
  from_port                    = 22
  to_port                      = 22
  description                  = "Bastion SG identity only"
}
resource "aws_vpc_security_group_egress_rule" "bastion_to_private" {
  security_group_id            = aws_security_group.public.id
  referenced_security_group_id = aws_security_group.private.id
  ip_protocol                  = "tcp"
  from_port                    = 22
  to_port                      = 22
  description                  = "Only SSH to private group"
}
resource "aws_vpc_security_group_egress_rule" "https" {
  for_each          = { public = aws_security_group.public.id, private = aws_security_group.private.id }
  security_group_id = each.value
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
  description       = "HTTPS outbound only; DNS uses VPC resolver"
}
output "public_sg_id" { value = aws_security_group.public.id }
output "private_sg_id" { value = aws_security_group.private.id }
