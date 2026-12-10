variable "name" { type = string }
variable "ami_id" { type = string }
variable "instance_type" { type = string }
variable "public_key" { type = string }
variable "public_subnet_id" { type = string }
variable "private_subnet_id" { type = string }
variable "public_sg_id" { type = string }
variable "private_sg_id" { type = string }
resource "aws_key_pair" "this" {
  key_name_prefix = "${var.name}-"
  public_key      = trimspace(var.public_key)
}
resource "aws_instance" "public" {
  #checkov:skip=CKV_AWS_88:Public bastion is explicitly required; SSH is limited to administrator IPv4 /32.
  #checkov:skip=CKV2_AWS_41:SSH-only instance needs no AWS API credentials; Academy forbids creating instance-profile roles.
  ami                         = var.ami_id
  instance_type               = var.instance_type
  subnet_id                   = var.public_subnet_id
  vpc_security_group_ids      = [var.public_sg_id]
  associate_public_ip_address = true
  key_name                    = aws_key_pair.this.key_name
  monitoring                  = true
  ebs_optimized               = true
  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }
  root_block_device {
    volume_size           = 8
    volume_type           = "gp3"
    encrypted             = true
    delete_on_termination = true
  }
  credit_specification { cpu_credits = "standard" }
  tags = { Name = "${var.name}-public-ec2" }
}
resource "aws_instance" "private" {
  #checkov:skip=CKV2_AWS_41:SSH-only instance needs no AWS API credentials; Academy forbids creating instance-profile roles.
  ami                         = var.ami_id
  instance_type               = var.instance_type
  subnet_id                   = var.private_subnet_id
  vpc_security_group_ids      = [var.private_sg_id]
  associate_public_ip_address = false
  key_name                    = aws_key_pair.this.key_name
  monitoring                  = true
  ebs_optimized               = true
  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }
  root_block_device {
    volume_size           = 8
    volume_type           = "gp3"
    encrypted             = true
    delete_on_termination = true
  }
  credit_specification { cpu_credits = "standard" }
  tags = { Name = "${var.name}-private-ec2" }
}
output "public_instance_id" { value = aws_instance.public.id }
output "private_instance_id" { value = aws_instance.private.id }
output "public_ip" { value = aws_instance.public.public_ip }
output "private_ip" { value = aws_instance.private.private_ip }
