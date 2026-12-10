"""Build an SSH config from Terraform map or CloudFormation Outputs array."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("outputs", type=Path)
    parser.add_argument("--name", choices=["tf", "cfn"], required=True)
    args = parser.parse_args()
    data = json.loads(args.outputs.read_text())
    if isinstance(data, list):
        data = {x["OutputKey"]: x["OutputValue"] for x in data}
    output = ROOT / f".local/ssh-{args.name}.config"
    output.write_text(f'''Host lab1-{args.name}-public lab1-{args.name}-private
    User ec2-user
    IdentityFile "{ROOT / '.local/lab1'}"
    IdentitiesOnly yes
    StrictHostKeyChecking accept-new
    UserKnownHostsFile "{ROOT / '.local/known_hosts'}"

Host lab1-{args.name}-public
    HostName {data['PublicIp']}

Host lab1-{args.name}-private
    HostName {data['PrivateIp']}
    ProxyJump lab1-{args.name}-public
''')
    output.chmod(0o600)
    print(f"ssh -F {output} lab1-{args.name}-private")


if __name__ == "__main__":
    main()
