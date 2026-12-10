# Optional deployment driver. Infrastructure inside the stack is provisioned by
# CloudFormation from the same JSON templates as the AWS CLI workflow.
terraform {
  required_version = ">= 1.7, < 2.0"
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 6.0" }
  }
}
variable "region" {
  type    = string
  default = "us-west-2"
}
provider "aws" {
  region = var.region
  default_tags {
    tags = { Project = "nt548-lab1-cfn", Course = "NT548", ManagedBy = "CloudFormationRunner" }
  }
}
variable "template_bucket" {
  description = "Existing private bucket in the same region (created outside this runner to avoid Academy's denied GetBucketObjectLockConfiguration)."
  type        = string
}
resource "aws_s3_bucket_public_access_block" "templates" {
  bucket                  = var.template_bucket
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
resource "aws_s3_bucket_server_side_encryption_configuration" "templates" {
  bucket = var.template_bucket
  rule {
    apply_server_side_encryption_by_default { sse_algorithm = "AES256" }
  }
}
resource "aws_s3_bucket_versioning" "templates" {
  bucket = var.template_bucket
  versioning_configuration { status = "Enabled" }
}
resource "aws_s3_object" "templates" {
  for_each     = toset(["network", "security", "compute"])
  bucket       = var.template_bucket
  key          = "lab1/${each.key}.json"
  source       = "${path.module}/../templates/${each.key}.json"
  source_hash  = filemd5("${path.module}/../templates/${each.key}.json")
  content_type = "application/json"
  depends_on = [
    aws_s3_bucket_public_access_block.templates,
    aws_s3_bucket_server_side_encryption_configuration.templates,
    aws_s3_bucket_versioning.templates
  ]
}
locals {
  root = jsondecode(file("${path.module}/../main.json"))
  packaged = merge(local.root, {
    Resources = { for name, resource in local.root.Resources : name => merge(resource, {
      Properties = merge(resource.Properties, {
        TemplateURL = "https://${var.template_bucket}.s3.${var.region}.amazonaws.com/${aws_s3_object.templates[lower(name)].key}"
      })
    }) }
  })
  parameters = { for p in jsondecode(file("${path.module}/../../.local/cfn-parameters.json")) : p.ParameterKey => p.ParameterValue }
}
resource "aws_cloudformation_stack" "lab" {
  name          = "nt548-lab1-cfn"
  template_body = jsonencode(local.packaged)
  parameters    = local.parameters
  capabilities  = ["CAPABILITY_NAMED_IAM", "CAPABILITY_AUTO_EXPAND"]
  depends_on    = [aws_s3_object.templates]
  timeouts {
    create = "40m"
    update = "40m"
    delete = "40m"
  }
}
output "lab" { value = aws_cloudformation_stack.lab.outputs }
output "template_bucket" { value = var.template_bucket }
