output "vpc_id" {
  value = aws_vpc.lab.id
}

# AWS creates this group when it creates the VPC.
output "default_security_group_id" {
  value = aws_vpc.lab.default_security_group_id
}

output "public_subnet_id" {
  value = aws_subnet.public.id
}

output "private_subnet_id" {
  value = aws_subnet.private.id
}

output "internet_gateway_id" {
  value = aws_internet_gateway.lab.id
}
