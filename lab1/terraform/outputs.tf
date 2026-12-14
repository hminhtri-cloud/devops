output "vpc_id" {
  value = module.network.vpc_id
}

output "default_security_group_id" {
  value = module.network.default_security_group_id
}

output "public_subnet_id" {
  value = module.network.public_subnet_id
}

output "private_subnet_id" {
  value = module.network.private_subnet_id
}

output "internet_gateway_id" {
  value = module.network.internet_gateway_id
}

output "nat_gateway_id" {
  value = module.nat.nat_gateway_id
}

output "nat_public_ip" {
  value = module.nat.nat_public_ip
}

output "public_route_table_id" {
  value = module.routes.public_route_table_id
}

output "private_route_table_id" {
  value = module.routes.private_route_table_id
}

output "public_security_group_id" {
  value = module.security.public_security_group_id
}

output "private_security_group_id" {
  value = module.security.private_security_group_id
}

output "public_instance_id" {
  value = module.ec2.public_instance_id
}

output "private_instance_id" {
  value = module.ec2.private_instance_id
}

output "public_ip" {
  value = module.ec2.public_ip
}

output "private_ip" {
  value = module.ec2.private_ip
}
