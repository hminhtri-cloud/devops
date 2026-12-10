"""Capture real local verification; no AWS provisioning, Git commits or pushes."""
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    reports = ROOT / "reports"
    reports.mkdir(exist_ok=True)
    ci_python = os.getenv("CI_PYTHON", sys.executable)
    cfn_lint = str(Path(ci_python).parent / "cfn-lint")
    taskcat = os.getenv("TASKCAT_BIN", str(ROOT / ".venv-taskcat/bin/taskcat"))
    steps = [
        ("terraform-fmt", ["terraform", "-chdir=terraform", "fmt", "-check", "-recursive"], ROOT),
        ("terraform-validate", ["terraform", "-chdir=terraform", "validate"], ROOT),
        ("checkov", [ci_python, "scripts/scan_terraform.py"], ROOT),
        ("cfn-lint", [cfn_lint, "--non-zero-exit-code", "warning", "-t", "cloudformation/infra.yaml", "pipeline/pipeline.yaml", "bootstrap/state.yaml"], ROOT),
        ("taskcat-lint", [taskcat, "lint", "--input-file", ".taskcat.yml", "--project-root", ".", "--strict"], ROOT),
        ("contracts", [ci_python, "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py", "-v"], ROOT),
        ("microservices", ["npm", "run", "test:coverage"], ROOT / "microservices"),
        ("ci-compose", ["docker", "compose", "-f", "ci/compose.yaml", "config", "--quiet"], ROOT),
        ("app-compose", ["docker", "compose", "-f", "microservices/compose.yaml", "config", "--quiet"], ROOT),
        ("actionlint", ["docker", "run", "--rm", "-v", f"{ROOT / '.github/workflows'}:/workflows:ro", "rhysd/actionlint:1.7.7", "/workflows/terraform.yml"], ROOT),
        ("kubeconform", ["docker", "run", "--rm", "-v", f"{ROOT / 'k8s'}:/manifests:ro", "ghcr.io/yannh/kubeconform:v0.7.0", "-strict", "-summary", "/manifests/manifests.json"], ROOT),
    ]
    results = []
    for name, command, cwd in steps:
        try:
            completed = subprocess.run(command, cwd=cwd, text=True, capture_output=True, timeout=240)
            content = completed.stdout + completed.stderr
            passed = completed.returncode == 0
        except subprocess.TimeoutExpired:
            content, passed = "Verification command timed out", False
        (reports / f"{name}.log").write_text(content)
        results.append({"check": name, "passed": passed, "log": f"reports/{name}.log"})
        print(f"{'PASS' if passed else 'FAIL'} {name}", flush=True)
    # A negative fixture proves the gate really rejects an open SSH rule.
    negative = subprocess.run([ci_python, "scripts/scan_terraform.py", "--directory", "tests/fixtures", "--output", "reports/checkov-negative.json"], cwd=ROOT, capture_output=True, text=True, timeout=240)
    negative_report = json.loads((reports / "checkov-negative.json").read_text())
    found = any(r["check_id"] == "CKV_AWS_24" for r in negative_report.get("results", {}).get("failed_checks", []))
    results.append({"check": "security-gate-negative-fixture", "passed": negative.returncode == 1 and found, "log": "reports/checkov-negative.json"})
    summary = {"timestamp": datetime.now(timezone.utc).isoformat(), "checks": results}
    (reports / "local-verification.json").write_text(json.dumps(summary, indent=2) + "\n")
    return 0 if all(r["passed"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
