"""Run Checkov as a blocking gate; retain its actual JSON result on failure."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--directory", type=Path, default=ROOT / "terraform")
    parser.add_argument("--output", type=Path, default=ROOT / "reports/checkov.json")
    args = parser.parse_args()
    checkov = shutil.which("checkov") or str(Path(sys.executable).parent / "checkov")
    result = subprocess.run([checkov, "--directory", str(args.directory), "--framework", "terraform", "--download-external-modules", "false", "--skip-download", "--output", "json", "--quiet"], capture_output=True, text=True, cwd=ROOT, timeout=180)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(result.stdout)
    if result.stderr:
        print(result.stderr, file=sys.stderr)
    try:
        reports = json.loads(result.stdout)
        if isinstance(reports, dict):
            reports = [reports]
        for report in reports:
            print(json.dumps(report.get("summary", {}), indent=2))
            for failure in report.get("results", {}).get("failed_checks", []):
                print(f"FAIL {failure['check_id']}: {failure['resource']} - {failure['check_name']}")
    except json.JSONDecodeError:
        print("Checkov did not return valid JSON; security gate fails.", file=sys.stderr)
        return 2
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
