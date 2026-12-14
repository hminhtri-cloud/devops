locals {
  name = "nt548-tf"
}

module "network" {
  source = "./modules/network"

  name              = local.name
  availability_zone = var.availability_zone
}

module "nat" {
  source = "./modules/nat"

  name             = local.name
  public_subnet_id = module.network.public_subnet_id

  # Wait for the Internet Gateway attachment before creating the public NAT.
  depends_on = [module.network]
}

module "routes" {
  source = "./modules/routes"

  name                = local.name
  vpc_id              = module.network.vpc_id
  public_subnet_id    = module.network.public_subnet_id
  private_subnet_id   = module.network.private_subnet_id
  internet_gateway_id = module.network.internet_gateway_id
  nat_gateway_id      = module.nat.nat_gateway_id
}

module "security" {
  source = "./modules/security"

  name       = local.name
  vpc_id     = module.network.vpc_id
  admin_cidr = var.admin_cidr
}

module "ec2" {
  source = "./modules/ec2"

  name                      = local.name
  key_name                  = var.key_name
  instance_type             = var.instance_type
  public_subnet_id          = module.network.public_subnet_id
  private_subnet_id         = module.network.private_subnet_id
  public_security_group_id  = module.security.public_security_group_id
  private_security_group_id = module.security.private_security_group_id

  depends_on = [module.routes]
}
