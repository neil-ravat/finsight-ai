"""Offline safety checks for the CloudFormation plan and resolved Compose configuration."""

import argparse
import json
from pathlib import Path


def verify(template, compose):
    resources = template["Resources"]
    sg = resources["SecurityGroup"]["Properties"]
    assert sg["SecurityGroupIngress"] == [], "No inbound security-group rules are allowed"
    assert {r["FromPort"] for r in sg["SecurityGroupEgress"]} == {80, 443}
    instance = resources["Instance"]["Properties"]
    assert instance["InstanceType"] == "t4g.medium"
    assert instance["CreditSpecification"]["CPUCredits"] == "standard"
    assert instance["MetadataOptions"]["HttpTokens"] == "required"
    assert instance["MetadataOptions"]["HttpPutResponseHopLimit"] == 1
    assert "UserData" not in instance and "KeyName" not in instance
    disk = instance["BlockDeviceMappings"][0]["Ebs"]
    assert disk["Encrypted"] and disk["VolumeType"] == "gp3" and disk["VolumeSize"] == 30
    bucket = resources["ArtifactBackupBucket"]
    assert bucket["DeletionPolicy"] == "Retain"
    assert all(bucket["Properties"]["PublicAccessBlockConfiguration"].values())
    assert bucket["Properties"]["VersioningConfiguration"]["Status"] == "Enabled"
    assert bucket["Properties"]["BucketEncryption"]
    statements = resources["InstanceRole"]["Properties"]["Policies"][0]["PolicyDocument"][
        "Statement"
    ]
    actions = {a for s in statements for a in s["Action"]}
    assert actions == {
        "ssm:UpdateInstanceInformation",
        "ssmmessages:CreateControlChannel",
        "ssmmessages:CreateDataChannel",
        "ssmmessages:OpenControlChannel",
        "ssmmessages:OpenDataChannel",
        "s3:GetObject",
        "s3:PutObject",
        "s3:AbortMultipartUpload",
    }
    doc = resources["UiTunnelDocument"]["Properties"]["Content"]
    assert doc["sessionType"] == "Port" and doc["properties"]["portNumber"] == "8501"
    assert "portNumber" not in doc.get("parameters", {})
    operator = resources["UiOperatorPolicy"]["Properties"]["PolicyDocument"]["Statement"][0]
    assert operator["Condition"]["BoolIfExists"]["ssm:SessionDocumentAccessCheck"] == "true"
    services = compose["services"]
    release = json.loads(Path(__file__).with_name("release-images.json").read_text())
    assert set(services) == {"api", "ui", "qdrant", "prepare"}
    for name, service in services.items():
        role = "qdrant" if name == "qdrant" else "application"
        assert service["image"] == release[role]["reference"], "Use the scanned image digest"
        assert service["pull_policy"] == "never", "Only locally loaded audited images are allowed"
        assert service["platform"] == "linux/arm64"
        assert service["read_only"] and service["cap_drop"] == ["ALL"]
        assert "no-new-privileges:true" in service["security_opt"]
        assert service["logging"]["driver"] == "local"
        if name != "ui":
            assert not service.get("ports")
            assert set(service["networks"]) == {"research"}
    ui = services["ui"]
    assert len(ui["ports"]) == 1 and ui["ports"][0]["host_ip"] == "127.0.0.1"
    assert ui["ports"][0]["target"] == 8501
    assert not ui.get("secrets") and not ui.get("volumes")
    assert not any("KEY" in n or n.startswith("SEC_") for n in ui["environment"])
    assert compose["networks"]["research"]["internal"]
    assert next(v for v in services["api"]["volumes"] if v["target"] == "/data")["read_only"]
    backup = next(v for v in services["prepare"]["volumes"] if v["target"] == "/backups")
    assert backup["type"] == "bind" and not backup["bind"]["create_host_path"]
    return {"cloud_policy": "passed", "compose_isolation": "passed", "aws_calls": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("compose_json", type=Path)
    args = parser.parse_args()
    template = json.loads(Path(__file__).with_name("aws-stack.json").read_text())
    print(json.dumps(verify(template, json.loads(args.compose_json.read_text())), indent=2))
