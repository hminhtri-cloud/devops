variable "name" { type = string }
variable "vpc_id" { type = string }
variable "admin_cidr" { type = string }
resource "aws_security_group" "public" {
  #checkov:skip=CKV2_AWS_5:Checkov cannot resolve SG-to-instance edges across sibling modules; tests verify root wiring and compute attachments.
  name_prefix = "${var.name}-public-"
  description = "Bastion: SSH from one admin IPv4"
  vpc_id      = var.vpc_id
  ingress {
    description = "Administrator IPv4 /32 only"
    protocol    = "tcp"
    from_port   = 22
    to_port     = 22
    cidr_blocks = [var.admin_cidr]
  }
  egress {
    description = "HTTPS outbound only"
    protocol    = "tcp"
    from_port   = 443
    to_port     = 443
    cidr_blocks = ["0.0.0.0/0"]
  }
  egress {
    description = "Only SSH to private subnet; private ingress still trusts bastion SG"
    protocol    = "tcp"
    from_port   = 22
    to_port     = 22
    cidr_blocks = ["10.0.2.0/24"]
  }
  tags = { Name = "${var.name}-public-sg" }
}
resource "aws_security_group" "private" {
  #checkov:skip=CKV2_AWS_5:Checkov cannot resolve SG-to-instance edges across sibling modules; tests verify root wiring and compute attachments.
  name_prefix = "${var.name}-private-"
  description = "Private SSH from bastion group only"
  vpc_id      = var.vpc_id
  ingress {
    description     = "Bastion security group identity only"
    protocol        = "tcp"
    from_port       = 22
    to_port         = 22
    security_groups = [aws_security_group.public.id]
  }
  egress {
    description = "HTTPS through NAT only"
    protocol    = "tcp"
    from_port   = 443
    to_port     = 443
    cidr_blocks = ["0.0.0.0/0"]
  }
  tags = { Name = "${var.name}-private-sg" }
}
# All rules have one inline owner; do not mix inline and standalone managers.
output "public_sg_id" { value = aws_security_group.public.id }
output "private_sg_id" { value = aws_security_group.private.id }
