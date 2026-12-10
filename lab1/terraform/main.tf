data "aws_availability_zones" "available" {
  state = "available"
}
data "aws_ssm_parameter" "al2023" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64"
}
module "network" {
  source            = "./modules/network"
  name              = var.project
  availability_zone = data.aws_availability_zones.available.names[0]
}
module "security" {
  source     = "./modules/security"
  name       = var.project
  vpc_id     = module.network.vpc_id
  admin_cidr = var.admin_cidr
}
module "compute" {
  source            = "./modules/compute"
  name              = var.project
  ami_id            = data.aws_ssm_parameter.al2023.value
  instance_type     = var.instance_type
  public_key        = file(pathexpand(var.public_key_path))
  public_subnet_id  = module.network.public_subnet_id
  private_subnet_id = module.network.private_subnet_id
  public_sg_id      = module.security.public_sg_id
  private_sg_id     = module.security.private_sg_id
  depends_on        = [module.network]
}
