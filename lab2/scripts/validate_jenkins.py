"""Validate Jenkinsfile using the real Declarative parser in a disposable local container."""
import http.cookiejar
import http.client
import json
from pathlib import Path
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[1]


def main():
    name = f"nt548-lab2-jenkins-validate-{uuid.uuid4().hex[:8]}"
    subprocess.run(["docker", "run", "--rm", "-d", "--name", name, "-p", "127.0.0.1::8080", "-e", "JAVA_OPTS=-Djenkins.install.runSetupWizard=false -Xmx768m", "nt548-lab2-ci-jenkins:latest"], check=True, capture_output=True)
    try:
        port = subprocess.check_output(["docker", "port", name, "8080/tcp"], text=True).strip().rsplit(":", 1)[1]
        base = f"http://127.0.0.1:{port}"
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        for _ in range(120):
            try:
                with opener.open(f"{base}/crumbIssuer/api/json", timeout=5) as response:
                    crumb = json.load(response)
                break
            except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.HTTPException):
                time.sleep(1)
        else:
            raise RuntimeError("Disposable Jenkins validator did not become ready")
        body = urllib.parse.urlencode({"jenkinsfile": (ROOT / "Jenkinsfile").read_text()}).encode()
        request = urllib.request.Request(f"{base}/pipeline-model-converter/validate", data=body, headers={crumb["crumbRequestField"]: crumb["crumb"]})
        with opener.open(request, timeout=30) as response:
            result = response.read().decode()
        report = {"status": "PASS" if "Jenkinsfile successfully validated" in result else "FAIL", "parserOutput": result}
        (ROOT / "reports/jenkins-validation.json").write_text(json.dumps(report, indent=2) + "\n")
        print(result)
        return 0 if report["status"] == "PASS" else 1
    finally:
        subprocess.run(["docker", "stop", name], check=True, capture_output=True)


if __name__ == "__main__":
    raise SystemExit(main())
