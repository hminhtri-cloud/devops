variable "region" {
  type    = string
  default = "us-west-2"
}
variable "project" {
  type    = string
  default = "nt548-lab2-tf"
}
variable "availability_zone" {
  description = "Pinned AZ to avoid silently changing placement as AWS adds AZs."
  type        = string
  default     = "us-west-2a"
  validation {
    condition     = startswith(var.availability_zone, var.region)
    error_message = "availability_zone must belong to region."
  }
}
variable "admin_cidr" {
  type = string
  validation {
    condition     = can(cidrnetmask(var.admin_cidr)) && can(regex("/32$", var.admin_cidr))
    error_message = "Supply your current public IPv4 /32; never 0.0.0.0/0."
  }
}
variable "public_key" {
  description = "OpenSSH public key, never the private key. Supply via TF_VAR_public_key."
  type        = string
  validation {
    condition     = can(regex("^ssh-ed25519 ", trimspace(var.public_key)))
    error_message = "Provide an OpenSSH ed25519 public key."
  }
}
variable "instance_type" {
  type    = string
  default = "t3.micro"
  validation {
    condition     = var.instance_type == "t3.micro"
    error_message = "This configuration requires t3.micro (EBS optimized x86_64)."
  }
}
