output "lab" {
  description = "Identifiers for tests and SSH; contains no private key."
  value = {
    VpcId               = module.network.vpc_id
    PublicSubnetId      = module.network.public_subnet_id
    PrivateSubnetId     = module.network.private_subnet_id
    InternetGatewayId   = module.network.igw_id
    NatGatewayId        = module.network.nat_id
    PublicRouteTableId  = module.network.public_route_table_id
    PrivateRouteTableId = module.network.private_route_table_id
    DefaultSgId         = module.network.default_security_group_id
    PublicSgId          = module.security.public_sg_id
    PrivateSgId         = module.security.private_sg_id
    PublicInstanceId    = module.compute.public_instance_id
    PrivateInstanceId   = module.compute.private_instance_id
    PublicIp            = module.compute.public_ip
    PrivateIp           = module.compute.private_ip
    AdminCidr           = var.admin_cidr
  }
}
