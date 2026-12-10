"""Generate a workstation-only SSH key and Terraform configuration."""
import argparse
import ipaddress
import json
from pathlib import Path
import subprocess
import urllib.request

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ip", help="Override public IPv4 detection")
    parser.add_argument("--region", default="us-west-2")
    args = parser.parse_args()
    if args.ip:
        ip = str(ipaddress.IPv4Address(args.ip))
    else:
        with urllib.request.urlopen("https://checkip.amazonaws.com", timeout=15) as response:
            ip = str(ipaddress.IPv4Address(response.read().decode().strip()))
    local = ROOT / ".local"
    local.mkdir(exist_ok=True, mode=0o700)
    key = local / "lab1"
    if not key.exists():
        subprocess.run(["ssh-keygen", "-t", "ed25519", "-f", str(key), "-N", "", "-C", "nt548-lab1"], check=True)
    if not key.with_suffix(".pub").exists():
        raise RuntimeError("Private key exists but public key missing; recover with ssh-keygen -y.")
    key.chmod(0o600)
    config = ROOT / "terraform" / "terraform.tfvars"
    if config.exists():
        print(f"Keep existing {config}; verify admin_cidr is {ip}/32")
    else:
        config.write_text(f'region = "{args.region}"\nadmin_cidr = "{ip}/32"\npublic_key_path = "../.local/lab1.pub"\n')
    parameters = [
        {"ParameterKey": "AdminCidr", "ParameterValue": f"{ip}/32"},
        {"ParameterKey": "PublicKey", "ParameterValue": key.with_suffix(".pub").read_text().strip()},
    ]
    (local / "cfn-parameters.json").write_text(json.dumps(parameters, indent=2) + "\n")
    print(f"Admin CIDR: {ip}/32; private key stays in .local/lab1 (gitignored).")


if __name__ == "__main__":
    main()
