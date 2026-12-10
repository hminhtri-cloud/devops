"""Offline packaging for templates already uploaded to a private S3 bucket."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bucket", required=True)
    parser.add_argument("--region", default="us-west-2")
    parser.add_argument("--prefix", default="lab1")
    args = parser.parse_args()
    template = json.loads((ROOT / "cloudformation/main.json").read_text())
    for resource in template["Resources"].values():
        name = Path(resource["Properties"]["TemplateURL"]).name
        resource["Properties"]["TemplateURL"] = f"https://{args.bucket}.s3.{args.region}.amazonaws.com/{args.prefix}/{name}"
    output = ROOT / ".local/cfn-main.json"
    output.parent.mkdir(exist_ok=True, mode=0o700)
    output.write_text(json.dumps(template, indent=2) + "\n")
    print(output)


if __name__ == "__main__":
    main()
