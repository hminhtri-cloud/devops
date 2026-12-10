terraform {
  required_version = ">= 1.10, < 2.0"
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 6.0" }
  }
  # Stable state across GitHub runners; bucket must be bootstrapped first.
  backend "s3" {}
}
provider "aws" {
  region = var.region
  default_tags {
    tags = { Project = var.project, ManagedBy = "Terraform", Course = "NT548-Lab2" }
  }
}
