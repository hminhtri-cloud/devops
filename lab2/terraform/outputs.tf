output "lab" {
  value = {
    VpcId             = module.network.vpc_id
    PublicSubnetId    = module.network.public_subnet_id
    PrivateSubnetId   = module.network.private_subnet_id
    NatGatewayId      = module.network.nat_id
    PublicInstanceId  = module.compute.public_instance_id
    PrivateInstanceId = module.compute.private_instance_id
    PublicIp          = module.compute.public_ip
    PrivateIp         = module.compute.private_ip
    PublicSgId        = module.security.public_sg_id
    PrivateSgId       = module.security.private_sg_id
  }
}
