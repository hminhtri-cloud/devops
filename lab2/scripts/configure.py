"""Generate runtime Taskcat/CloudFormation parameter files from PUBLIC values."""
import argparse
import base64
import ipaddress
import json
import os
from pathlib import Path
import re

import yaml

ROOT = Path(__file__).resolve().parents[1]


def validate_key(key):
    if "\n" in key or "\r" in key:
        raise ValueError("Public key must be one line")
    parts = key.strip().split()
    if len(parts) < 2 or parts[0] != "ssh-ed25519":
        raise ValueError("Expected OpenSSH ssh-ed25519 PUBLIC key")
    data = base64.b64decode(parts[1], validate=True)
    if len(data) != 51 or data[:19] != b"\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20":
        raise ValueError("Invalid ed25519 public-key encoding")
    # Comments are unnecessary in parameters and may contain personal data.
    return " ".join(parts[:2])


def taskcat_bucket_prefix(bucket, region):
    # Taskcat appends -REGION in regional mode. Legacy mode assumes us-east-1.
    suffix = f"-{region}"
    if not bucket.endswith(suffix) or len(bucket) <= len(suffix):
        raise ValueError(f"Taskcat bucket must end with {suffix}; pipeline artifact bucket already follows this convention")
    return bucket[:-len(suffix)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--admin-cidr", default=os.getenv("ADMIN_CIDR"))
    parser.add_argument("--public-key-file", type=Path)
    parser.add_argument("--bucket", default=os.getenv("TASKCAT_BUCKET"), help="Existing bucket name ending in -REGION")
    parser.add_argument("--region", default=os.getenv("LAB_REGION", "us-west-2"))
    parser.add_argument("--project-name", default=os.getenv("PROJECT_NAME", "nt548-lab2"))
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z][a-z0-9-]{2,23}", args.project_name):
        raise ValueError("project-name must match the pipeline ProjectName constraint")
    if not args.admin_cidr or not args.bucket:
        parser.error("Supply --admin-cidr and --bucket (or ADMIN_CIDR/TASKCAT_BUCKET)")
    network = ipaddress.IPv4Network(args.admin_cidr, strict=True)
    if network.prefixlen != 32:
        raise ValueError("Only a single IPv4 /32 is allowed for SSH")
    key = args.public_key_file.read_text().strip() if args.public_key_file else os.getenv("PUBLIC_KEY", "").strip()
    key = validate_key(key)
    config = yaml.safe_load((ROOT / ".taskcat.yml").read_text())
    config["project"].update({"name": args.project_name, "regions": [args.region], "s3_bucket": taskcat_bucket_prefix(args.bucket, args.region), "s3_regional_buckets": True, "parameters": {"AdminCidr": str(network), "PublicKey": key}})
    config["tests"]["infrastructure"]["stack_name_prefix"] = f"tcat-{args.project_name}"
    role_arn = os.getenv("CFN_ROLE_ARN", "")
    if role_arn:
        if not re.fullmatch(r"arn:[a-z-]+:iam::[0-9]{12}:role/[A-Za-z0-9+=,.@_/-]+", role_arn):
            raise ValueError("Invalid CFN_ROLE_ARN")
        config["project"]["role_name"] = role_arn.split(":role/", 1)[1]
    local = ROOT / ".local"
    local.mkdir(exist_ok=True, mode=0o700)
    (local / "taskcat.yml").write_text(yaml.safe_dump(config, sort_keys=False))
    params = config["project"]["parameters"]
    (local / "parameters.json").write_text(json.dumps([{"ParameterKey": k, "ParameterValue": v} for k, v in params.items()], indent=2) + "\n")
    (local / "template-config.json").write_text(json.dumps({"Parameters": params}, indent=2) + "\n")
    print("Generated .local/taskcat.yml, parameters.json and template-config.json (public values only).")


if __name__ == "__main__":
    main()
