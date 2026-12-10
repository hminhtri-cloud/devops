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
resource "aws_instance" "this" {
  #checkov:skip=CKV_AWS_88:Only the assignment bastion gets a public IP; private instance has associate_public_ip_address=false.
  #checkov:skip=CKV2_AWS_41:SSH-only lab requires no AWS API credentials on EC2; Academy disallows creating instance-profile roles.
  for_each                    = toset(["public", "private"])
  ami                         = var.ami_id
  instance_type               = var.instance_type
  subnet_id                   = each.key == "public" ? var.public_subnet_id : var.private_subnet_id
  vpc_security_group_ids       = [each.key == "public" ? var.public_sg_id : var.private_sg_id]
  associate_public_ip_address = each.key == "public"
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
  tags = { Name = "${var.name}-${each.key}-ec2" }
}
output "public_instance_id" { value = aws_instance.this["public"].id }
output "private_instance_id" { value = aws_instance.this["private"].id }
output "public_ip" { value = aws_instance.this["public"].public_ip }
output "private_ip" { value = aws_instance.this["private"].private_ip }
