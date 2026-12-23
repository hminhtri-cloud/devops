variable "aws_region" {
  type        = string
  description = "AWS region for the lab."
  default     = "ap-southeast-2"
}

variable "availability_zone" {
  type        = string
  description = "One Availability Zone in the selected region."
}

variable "key_name" {
  type        = string
  description = "Name of an existing EC2 key pair in the selected region."
}

variable "admin_cidr" {
  type        = string
  description = "Public IPv4 address of the SSH client, with a /32 suffix."
  nullable    = false

  validation {
    condition     = can(cidrnetmask(var.admin_cidr)) && can(regex("/32$", var.admin_cidr))
    error_message = "Enter one valid public IPv4 address with /32"
  }
}

variable "instance_type" {
  type        = string
  description = "An x86_64 EC2 instance type."
  default     = "t3.micro"
}
