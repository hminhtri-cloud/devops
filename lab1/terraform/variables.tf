variable "region" {
  type    = string
  default = "us-west-2"
}
variable "project" {
  type    = string
  default = "nt548-lab1-tf"
}
variable "admin_cidr" {
  description = "Your current public IPv4 address with /32."
  type        = string
  validation {
    condition     = can(cidrnetmask(var.admin_cidr)) && can(regex("/32$", var.admin_cidr))
    error_message = "admin_cidr must be a valid IPv4 /32, never 0.0.0.0/0."
  }
}
variable "public_key_path" {
  type    = string
  default = "../.local/lab1.pub"
}
variable "instance_type" {
  type    = string
  default = "t3.micro"
  validation {
    condition     = contains(["t3.micro", "t2.micro"], var.instance_type)
    error_message = "Use an x86_64 micro instance allowed by your Academy lab."
  }
}
