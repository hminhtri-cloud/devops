"""Render immutable image tags without changing tracked Kubernetes manifests."""
import argparse
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--image-prefix", default="nt548-lab2")
    parser.add_argument("--tag", default="dev")
    parser.add_argument("--output", type=Path, default=ROOT / "reports/k8s-rendered.json")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z0-9][a-z0-9./:_-]*", args.image_prefix) or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}", args.tag):
        raise ValueError("Invalid image prefix or tag")
    manifest = json.loads((ROOT / "k8s/manifests.json").read_text())
    for item in manifest["items"]:
        if item["kind"] == "Deployment":
            for container in item["spec"]["template"]["spec"]["containers"]:
                container["image"] = f"{args.image_prefix}/{container['name']}:{args.tag}"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(manifest, indent=2) + "\n")
    print(args.output)


if __name__ == "__main__":
    main()
