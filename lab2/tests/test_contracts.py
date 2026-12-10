"""Offline regression checks for deployment contracts and security boundaries."""
import base64
import importlib.util
from pathlib import Path
import re
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]


class CfnLoader(yaml.SafeLoader):
    pass


def intrinsic(loader, tag, node):
    if isinstance(node, yaml.ScalarNode):
        value = loader.construct_scalar(node)
        if tag == "GetAtt":
            value = value.split(".", 1)
    elif isinstance(node, yaml.SequenceNode):
        value = loader.construct_sequence(node)
    else:
        value = loader.construct_mapping(node)
    return {tag if tag == "Ref" else f"Fn::{tag}": value}


CfnLoader.add_multi_constructor("!", intrinsic)


def load(path):
    return yaml.load((ROOT / path).read_text(), Loader=CfnLoader)


class Contracts(unittest.TestCase):
    def test_sibling_module_security_group_attachments(self):
        root = (ROOT / "terraform/main.tf").read_text()
        compute = (ROOT / "terraform/modules/compute/main.tf").read_text()
        for label in ["public", "private"]:
            self.assertRegex(root, rf"{label}_sg_id\s*=\s*module\.security\.{label}_sg_id")
            block = compute.split(f'resource "aws_instance" "{label}"', 1)[1].split('\nresource ', 1)[0]
            self.assertRegex(block, rf"vpc_security_group_ids\s*=\s*\[var\.{label}_sg_id\]")

    def test_kubernetes_service_selectors_and_container_security(self):
        import json
        items = json.loads((ROOT / "k8s/manifests.json").read_text())["items"]
        deployments = {i["metadata"]["name"]: i for i in items if i["kind"] == "Deployment"}
        services = {i["metadata"]["name"]: i for i in items if i["kind"] == "Service"}
        self.assertEqual(set(deployments), {"catalog", "orders"})
        for name, deployment in deployments.items():
            pod = deployment["spec"]["template"]
            self.assertEqual(services[name]["spec"]["selector"], pod["metadata"]["labels"])
            container = pod["spec"]["containers"][0]
            self.assertIn(services[name]["spec"]["ports"][0]["targetPort"], [p["name"] for p in container["ports"]])
            self.assertFalse(pod["spec"]["automountServiceAccountToken"])
            self.assertTrue(pod["spec"]["securityContext"]["runAsNonRoot"])
            self.assertFalse(container["securityContext"]["allowPrivilegeEscalation"])
            self.assertIn("ALL", container["securityContext"]["capabilities"]["drop"])
            self.assertIn("livenessProbe", container)
            self.assertIn("readinessProbe", container)
        jenkins = (ROOT / "Jenkinsfile").read_text()
        self.assertLess(jenkins.index("stage('Quality gate')"), jenkins.index("stage('Deploy Kubernetes"))
        self.assertIn("waitForQualityGate abortPipeline: true", jenkins)

    def test_cfn_security_and_routing(self):
        template = load("cloudformation/infra.yaml")
        r = template["Resources"]
        pattern = template["Parameters"]["AdminCidr"]["AllowedPattern"]
        self.assertIsNotNone(re.fullmatch(pattern, "203.0.113.10/32"))
        for bad in ["0.0.0.0/0", "203.0.113.10/24", "999.1.1.1/32"]:
            self.assertIsNone(re.fullmatch(pattern, bad))
        self.assertFalse(r["PrivateInstance"]["Properties"]["NetworkInterfaces"][0]["AssociatePublicIpAddress"])
        private_rules = r["PrivateSg"]["Properties"]["SecurityGroupIngress"]
        self.assertEqual(len(private_rules), 1)
        self.assertNotIn("CidrIp", private_rules[0])
        self.assertEqual(private_rules[0]["SourceSecurityGroupId"], {"Fn::GetAtt": ["PublicSg", "GroupId"]})
        self.assertEqual(r["Nat"]["Properties"]["SubnetId"], {"Ref": "PublicSubnet"})
        self.assertEqual(r["PrivateRoute"]["Properties"]["NatGatewayId"], {"Ref": "Nat"})
        self.assertEqual(r["PublicRoute"]["Properties"]["GatewayId"], {"Ref": "Igw"})

    def test_build_deploy_artifact_contract(self):
        pipeline = load("pipeline/pipeline.yaml")["Resources"]["Pipeline"]["Properties"]
        self.assertEqual(pipeline["PipelineType"], "V2")
        self.assertEqual(pipeline["ExecutionMode"], "QUEUED")
        stages = pipeline["Stages"]
        self.assertEqual([s["Name"] for s in stages], ["Source", "ValidateAndTest", "Deploy"])
        self.assertEqual(stages[0]["Actions"][0]["ActionTypeId"]["Provider"], "CodeCommit")
        self.assertEqual(stages[0]["Actions"][0]["Configuration"]["PollForSourceChanges"], "true")
        build_output = stages[1]["Actions"][0]["OutputArtifacts"][0]["Name"]
        deploy = stages[2]["Actions"][0]
        buildspec = yaml.safe_load((ROOT / "buildspec.yml").read_text())
        for field in ["TemplatePath", "TemplateConfiguration"]:
            artifact, path = deploy["Configuration"][field].split("::")
            self.assertEqual(artifact, build_output)
            self.assertIn(path, buildspec["artifacts"]["files"])
        commands = buildspec["phases"]["build"]["commands"]
        self.assertTrue(any("taskcat test run" in c for c in commands))
        self.assertFalse(any("|| true" in c or "--no-delete" in c for c in commands))
        self.assertIn('test "$CODEBUILD_BUILD_SUCCEEDING" = "1"', buildspec["phases"]["post_build"]["commands"])
        taskcat = yaml.safe_load((ROOT / ".taskcat.yml").read_text())
        self.assertEqual(taskcat["tests"]["infrastructure"]["template"], "cloudformation/infra.yaml")

    def test_workflow_does_not_deploy_prs_and_persists_state(self):
        # BaseLoader preserves GitHub's YAML 'on' key rather than YAML1.1 bool conversion.
        workflow = yaml.load((ROOT / ".github/workflows/terraform.yml").read_text(), Loader=yaml.BaseLoader)
        self.assertIn("pull_request", workflow["on"])
        self.assertEqual(workflow["concurrency"]["cancel-in-progress"], "false")
        deploy = workflow["jobs"]["deploy"]
        self.assertIn("github.event_name != 'pull_request'", deploy["if"])
        self.assertIn("github.ref == 'refs/heads/main'", deploy["if"])
        self.assertIn("vars.ENABLE_AWS_DEPLOY == 'true'", deploy["if"])
        commands = "\n".join(s.get("run", "") for s in deploy["steps"])
        self.assertIn("key=nt548/lab2/terraform.tfstate", commands)
        self.assertIn("use_lockfile=true", commands)
        self.assertIn("encrypt=true", commands)
        self.assertNotIn("run_id", commands)
        creds = next(s for s in deploy["steps"] if s.get("uses", "").startswith("aws-actions/configure-aws-credentials"))
        self.assertIn("aws-session-token", creds["with"])
        self.assertFalse(any(s.get("uses", "").startswith("actions/upload-artifact") for s in deploy["steps"]))

    def test_parameter_generator_rejects_private_keys_and_non_host_cidr_inputs(self):
        spec = importlib.util.spec_from_file_location("configure", ROOT / "scripts/configure.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertEqual(module.taskcat_bucket_prefix("nt548-artifacts-123456789012-us-west-2", "us-west-2"), "nt548-artifacts-123456789012")
        with self.assertRaises(ValueError):
            module.taskcat_bucket_prefix("bucket-us-east-1", "us-west-2")
        encoded = base64.b64encode(b"\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20" + bytes(range(32))).decode()
        good = f"ssh-ed25519 {encoded} private-personal-comment"
        self.assertEqual(module.validate_key(good), f"ssh-ed25519 {encoded}")
        for bad in ["-----BEGIN OPENSSH PRIVATE KEY-----", "ssh-ed25519 invalid", good + "\nsecond line"]:
            with self.assertRaises(ValueError):
                module.validate_key(bad)


if __name__ == "__main__":
    unittest.main()
