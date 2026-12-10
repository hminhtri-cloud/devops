"""Offline contract checks, not a replacement for cfn-lint or AWS deployment."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class TemplateContracts(unittest.TestCase):
    def setUp(self):
        self.root = json.loads((ROOT / "cloudformation/main.json").read_text())
        self.children = {name: json.loads((ROOT / f"cloudformation/templates/{name}.json").read_text()) for name in ["network", "security", "compute"]}

    def test_nested_parameter_and_output_contracts(self):
        for resource in self.root["Resources"].values():
            child = self.children[Path(resource["Properties"]["TemplateURL"]).stem]
            supplied = set(resource["Properties"].get("Parameters", {}))
            required = {k for k, v in child.get("Parameters", {}).items() if "Default" not in v}
            self.assertTrue(required <= supplied)
            self.assertTrue(supplied <= set(child.get("Parameters", {})))
        def walk(node):
            if isinstance(node, dict):
                if "Fn::GetAtt" in node:
                    stack, attr = node["Fn::GetAtt"]
                    self.assertIn(attr.removeprefix("Outputs."), self.children[stack.lower()]["Outputs"])
                for value in node.values():
                    walk(value)
            elif isinstance(node, list):
                for value in node:
                    walk(value)
        walk(self.root)

    def test_no_public_ssh_or_private_public_ip(self):
        security = self.children["security"]["Resources"]
        pub = security["PublicSg"]["Properties"]["SecurityGroupIngress"]
        private = security["PrivateSg"]["Properties"]["SecurityGroupIngress"]
        self.assertEqual(len(pub), 1)
        self.assertEqual(pub[0]["CidrIp"], {"Ref": "AdminCidr"})
        self.assertEqual(private[0]["SourceSecurityGroupId"], {"Ref": "PublicSg"})
        self.assertNotIn("CidrIp", private[0])
        import re
        pattern = self.root["Parameters"]["AdminCidr"]["AllowedPattern"]
        self.assertIsNotNone(re.fullmatch(pattern, "203.0.113.10/32"))
        for invalid in ["0.0.0.0/0", "203.0.113.10/24", "999.1.1.1/32"]:
            self.assertIsNone(re.fullmatch(pattern, invalid))
        compute = self.children["compute"]["Resources"]
        self.assertFalse(compute["PrivateInstance"]["Properties"]["NetworkInterfaces"][0]["AssociatePublicIpAddress"])

    def test_nat_and_routes_are_coupled_correctly(self):
        resources = self.children["network"]["Resources"]
        self.assertEqual(resources["Nat"]["Properties"]["SubnetId"], {"Ref": "PublicSubnet"})
        self.assertEqual(resources["PublicRoute"]["Properties"]["GatewayId"], {"Ref": "Igw"})
        self.assertEqual(resources["PrivateRoute"]["Properties"]["NatGatewayId"], {"Ref": "Nat"})
        self.assertEqual(resources["PrivateAssociation"]["Properties"]["RouteTableId"], {"Ref": "PrivateRouteTable"})


if __name__ == "__main__":
    unittest.main()
