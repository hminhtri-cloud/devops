"""Read-only integration tests for BOTH implementations. Exit nonzero on failure."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys

import boto3
from botocore.exceptions import BotoCoreError, ClientError

ROOT = Path(__file__).resolve().parents[1]


def check_resources(ec2, lab, hardened_default=False):
    results = []

    def check(name, condition, actual):
        results.append({"test": name, "passed": bool(condition), "actual": actual})

    vpc = ec2.describe_vpcs(VpcIds=[lab["VpcId"]])["Vpcs"][0]
    check("VPC available with correct CIDR", vpc["State"] == "available" and vpc["CidrBlock"] == "10.0.0.0/16", vpc["CidrBlock"])
    subnets = {s["SubnetId"]: s for s in ec2.describe_subnets(SubnetIds=[lab["PublicSubnetId"], lab["PrivateSubnetId"]])["Subnets"]}
    for label, cidr, public in [("Public", "10.0.1.0/24", True), ("Private", "10.0.2.0/24", False)]:
        s = subnets[lab[f"{label}SubnetId"]]
        check(f"{label} subnet CIDR, VPC and public-IP setting", s["CidrBlock"] == cidr and s["VpcId"] == lab["VpcId"] and s["MapPublicIpOnLaunch"] == public, {k: s[k] for k in ["CidrBlock", "VpcId", "MapPublicIpOnLaunch"]})
    igw = ec2.describe_internet_gateways(InternetGatewayIds=[lab["InternetGatewayId"]])["InternetGateways"][0]
    check("IGW attached to lab VPC", any(a["VpcId"] == lab["VpcId"] and a["State"] == "available" for a in igw["Attachments"]), igw["Attachments"])
    nat = ec2.describe_nat_gateways(NatGatewayIds=[lab["NatGatewayId"]])["NatGateways"][0]
    check("Public NAT available with EIP in public subnet", nat["State"] == "available" and nat["SubnetId"] == lab["PublicSubnetId"] and nat["VpcId"] == lab["VpcId"] and nat["ConnectivityType"] == "public" and any(a.get("PublicIp") and a.get("AllocationId") for a in nat["NatGatewayAddresses"]), {k: nat[k] for k in ["State", "SubnetId", "NatGatewayAddresses"]})
    tables = {t["RouteTableId"]: t for t in ec2.describe_route_tables(RouteTableIds=[lab["PublicRouteTableId"], lab["PrivateRouteTableId"]])["RouteTables"]}
    for label, target, field in [("Public", lab["InternetGatewayId"], "GatewayId"), ("Private", lab["NatGatewayId"], "NatGatewayId")]:
        table = tables[lab[f"{label}RouteTableId"]]
        route_ok = any(r.get("DestinationCidrBlock") == "0.0.0.0/0" and r.get(field) == target and r.get("State") == "active" for r in table["Routes"])
        association_ok = any(a.get("SubnetId") == lab[f"{label}SubnetId"] and a.get("AssociationState", {}).get("State") == "associated" for a in table["Associations"])
        check(f"{label} route and explicit subnet association", route_ok and association_ok and table["VpcId"] == lab["VpcId"], {"Routes": table["Routes"], "Associations": table["Associations"]})
    groups = {s["GroupId"]: s for s in ec2.describe_security_groups(GroupIds=[lab["PublicSgId"], lab["PrivateSgId"], lab["DefaultSgId"]])["SecurityGroups"]}
    for label in ["Public", "Private"]:
        sg = groups[lab[f"{label}SgId"]]
        rules = sg["IpPermissions"]
        valid = len(rules) == 1
        if valid:
            r = rules[0]
            valid = r.get("IpProtocol") == "tcp" and r.get("FromPort") == 22 and r.get("ToPort") == 22 and not r.get("Ipv6Ranges") and not r.get("PrefixListIds")
            if label == "Public":
                valid = valid and [x["CidrIp"] for x in r.get("IpRanges", [])] == [lab["AdminCidr"]] and not r.get("UserIdGroupPairs")
            else:
                valid = valid and not r.get("IpRanges") and [x["GroupId"] for x in r.get("UserIdGroupPairs", [])] == [lab["PublicSgId"]]
        check(f"{label} SG exact SSH restriction", valid and sg["VpcId"] == lab["VpcId"], rules)
        check(f"{label} SG allows outbound Internet", any(r["IpProtocol"] == "-1" and any(i["CidrIp"] == "0.0.0.0/0" for i in r.get("IpRanges", [])) for r in sg["IpPermissionsEgress"]), sg["IpPermissionsEgress"])
    default = groups[lab["DefaultSgId"]]
    check("VPC default SG exists", default["GroupName"] == "default" and default["VpcId"] == lab["VpcId"], default["GroupId"])
    if hardened_default:
        check("Terraform default SG has no rules", not default["IpPermissions"] and not default["IpPermissionsEgress"], {"ingress": default["IpPermissions"], "egress": default["IpPermissionsEgress"]})
    reservations = ec2.describe_instances(InstanceIds=[lab["PublicInstanceId"], lab["PrivateInstanceId"]])["Reservations"]
    instances = {i["InstanceId"]: i for r in reservations for i in r["Instances"]}
    statuses = ec2.describe_instance_status(InstanceIds=list(instances), IncludeAllInstances=True)["InstanceStatuses"]
    status_by_id = {s["InstanceId"]: s for s in statuses}
    for label in ["Public", "Private"]:
        i = instances[lab[f"{label}InstanceId"]]
        expected_public = label == "Public"
        check(f"{label} EC2 state, subnet, SG and public IP", i["State"]["Name"] == "running" and i["VpcId"] == lab["VpcId"] and i["SubnetId"] == lab[f"{label}SubnetId"] and [g["GroupId"] for g in i["SecurityGroups"]] == [lab[f"{label}SgId"]] and bool(i.get("PublicIpAddress")) == expected_public, {"state": i["State"]["Name"], "subnet": i["SubnetId"], "groups": i["SecurityGroups"], "public_ip": i.get("PublicIpAddress")})
        check(f"{label} EC2 IMDSv2", i["MetadataOptions"]["HttpTokens"] == "required", i["MetadataOptions"])
        s = status_by_id.get(i["InstanceId"], {})
        check(f"{label} EC2 system/instance status checks", s.get("SystemStatus", {}).get("Status") == "ok" and s.get("InstanceStatus", {}).get("Status") == "ok", s)
    volume_ids = [b["Ebs"]["VolumeId"] for i in instances.values() for b in i["BlockDeviceMappings"] if "Ebs" in b]
    volumes = ec2.describe_volumes(VolumeIds=volume_ids)["Volumes"]
    check("All EC2 EBS volumes encrypted", bool(volumes) and all(v["Encrypted"] for v in volumes), [{"VolumeId": v["VolumeId"], "Encrypted": v["Encrypted"]} for v in volumes])
    return results


def check_ssh(lab, key, nat_public_ip):
    """ProxyCommand applies the same identity/host-key policy to both SSH hops."""
    import shlex
    common = ["ssh", "-i", str(key.resolve()), "-o", "IdentitiesOnly=yes", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", "-o", "StrictHostKeyChecking=accept-new", "-o", f"UserKnownHostsFile={ROOT / '.local' / 'known_hosts'}"]
    proxy = shlex.join(common + ["-W", "%h:%p", f"ec2-user@{lab['PublicIp']}"])
    commands = [
        ("Public EC2 SSH", common + [f"ec2-user@{lab['PublicIp']}", "printf public-ssh-ok"], "public-ssh-ok"),
        ("Private EC2 SSH through bastion", common + ["-o", f"ProxyCommand={proxy}", f"ec2-user@{lab['PrivateIp']}", "printf private-ssh-ok"], "private-ssh-ok"),
        ("Private HTTPS egress uses NAT EIP", common + ["-o", f"ProxyCommand={proxy}", f"ec2-user@{lab['PrivateIp']}", "curl -4 --fail --silent --show-error --max-time 20 https://checkip.amazonaws.com"], nat_public_ip),
    ]
    results = []
    for name, command, expected in commands:
        try:
            p = subprocess.run(command, capture_output=True, text=True, timeout=65)
            results.append({"test": name, "passed": p.returncode == 0 and p.stdout.strip() == expected, "actual": p.stdout.strip(), "stderr": p.stderr.strip()})
        except subprocess.TimeoutExpired:
            results.append({"test": name, "passed": False, "actual": "SSH timed out"})
    return results


def main():
    parser = argparse.ArgumentParser()
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--terraform", action="store_true")
    source.add_argument("--stack")
    parser.add_argument("--region", default="us-west-2")
    parser.add_argument("--profile")
    parser.add_argument("--ssh", action="store_true")
    parser.add_argument("--key", type=Path, default=ROOT / ".local" / "lab1")
    parser.add_argument("--output", type=Path, default=ROOT / ".local" / "test-results.json")
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    try:
        session = boto3.Session(profile_name=args.profile, region_name=args.region)
        if args.terraform:
            lab = json.loads(subprocess.check_output(["terraform", f"-chdir={ROOT / 'terraform'}", "output", "-json", "lab"], text=True))
        else:
            stack = session.client("cloudformation").describe_stacks(StackName=args.stack)["Stacks"][0]
            if stack["StackStatus"] not in ["CREATE_COMPLETE", "UPDATE_COMPLETE"]:
                raise RuntimeError(f"Stack not ready: {stack['StackStatus']}")
            lab = {o["OutputKey"]: o["OutputValue"] for o in stack["Outputs"]}
        ec2 = session.client("ec2")
        # Wait for boot/status so a fresh deploy is not misreported as a failure.
        ec2.get_waiter("instance_status_ok").wait(InstanceIds=[lab["PublicInstanceId"], lab["PrivateInstanceId"]], WaiterConfig={"Delay": 15, "MaxAttempts": 40})
        results = check_resources(ec2, lab, hardened_default=args.terraform)
        if args.ssh:
            nat = ec2.describe_nat_gateways(NatGatewayIds=[lab["NatGatewayId"]])["NatGateways"][0]
            results.extend(check_ssh(lab, args.key, nat["NatGatewayAddresses"][0]["PublicIp"]))
        report = {"timestamp": datetime.now(timezone.utc).isoformat(), "implementation": "Terraform" if args.terraform else "CloudFormation", "ssh_executed": args.ssh, "results": results}
        args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str) + "\n")
        for r in results:
            print(f"{'PASS' if r['passed'] else 'FAIL'}: {r['test']}")
        print(f"Evidence: {args.output}")
        return 0 if all(r["passed"] for r in results) else 1
    except (ClientError, BotoCoreError, RuntimeError, subprocess.CalledProcessError, KeyError, ValueError) as exc:
        args.output.write_text(json.dumps({"status": "BLOCKED", "error": str(exc)}, indent=2) + "\n")
        print(f"BLOCKED: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
