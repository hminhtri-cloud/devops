"""Publish actual integration results and outputs; no credentials/private keys."""
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def main():
    evidence = ROOT / "docs/evidence"
    evidence.mkdir(exist_ok=True)
    for implementation in ["terraform", "cloudformation"]:
        source = ROOT / f".local/{implementation}-tests.json"
        report = json.loads(source.read_text())
        if not report.get("results"):
            raise RuntimeError(f"No executed test results in {source}")
        (evidence / source.name).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
        print(f"{implementation}: {sum(r['passed'] for r in report['results'])}/{len(report['results'])} PASS")
    for name, directory in [("tf", "terraform"), ("cfn", "cloudformation/runner")]:
        outputs = json.loads(subprocess.check_output(["terraform", f"-chdir={ROOT / directory}", "output", "-json", "lab"], text=True))
        content = json.dumps(outputs, indent=2) + "\n"
        (ROOT / f".local/{name}-outputs.json").write_text(content)
        (evidence / f"{name}-outputs.json").write_text(content)


if __name__ == "__main__":
    main()
