# FinSight AI — Final AWS Release Decision Record

**Record ID:** AWS-RELEASE-GATE · **Date:** 28 November 2026

**Recommendation:** Conditional GO for a temporary, single-operator demonstration of the tested release, limited to **60 total running hours**, using only the verified offline corpus. **Current execution status: HOLD.** Acceptance of JTP-FS-4C confirms the completed engineering work; it does not explicitly accept the residual security risks or authorize AWS charges. Both decisions below remain pending.

| Required decision | Status | Explicit scope needed |
|---|---|---|
| Security-risk acceptance | **Not obtained** | Named owner accepts the 13 findings below for these exact images, private access and the agreed demonstration window; no public or multi-user release. |
| Resource/cost authorization | **Not obtained** | Intended AWS account, Mumbai resource list below, up to 60 running hours, estimated $4.54 plus excluded costs, and an agreed shutdown/retention date. |

## Remaining advisories and exposure

All 13 IDs appear in both final image scans. **Supported fix** means an available patch for the selected **Debian Trixie** packages, not an upstream commit or Debian unstable package. Vendor pages rechecked for this record still show **none** for every row. Some fixes exist upstream/unstable; mixing those into stable images would require separate compatibility work. The exposure column is an assessment using the accepted 4C runtime evidence, not proof that vulnerable code is harmless.

| Advisory / vendor source | Affected component | Supported fix | Practical exposure in this deployment |
|---|---|---|---|
| [CVE-2025-69720](https://security-tracker.debian.org/tracker/CVE-2025-69720) | ncurses / `infocmp` | No | Crafted terminfo can corrupt memory; installed utility is not invoked by FinSight. No terminfo-input endpoint. |
| [CVE-2026-54369](https://security-tracker.debian.org/tracker/CVE-2026-54369) | `libacl` | No | Symlink attack requires a privileged pathname ACL operation; none is exposed. Containers lack elevated capabilities. |
| [CVE-2026-107494](https://security-tracker.debian.org/tracker/CVE-2026-107494) | OpenSSL QUIC | No | QUIC peer can exhaust memory; this deployment uses TCP HTTP/HTTPS, not QUIC. |
| [CVE-2026-124709](https://security-tracker.debian.org/tracker/CVE-2026-124709) | OpenSSL QUIC server | No | Rejected/reset streams can retain memory; no QUIC server is configured. |
| [CVE-2026-119373](https://security-tracker.debian.org/tracker/CVE-2026-119373) | SQLite FTS5 | No | Crafted prefix queries can corrupt memory. FTS5 is compiled in, but application queries use DuckDB; no user SQLite SQL is accepted. |
| [CVE-2026-119374](https://security-tracker.debian.org/tracker/CVE-2026-119374) | SQLite FTS5 secure-delete | No | Malformed SQLite indexes can corrupt memory. No user database upload; only verified cached inputs are restored. |
| [CVE-2026-119379](https://security-tracker.debian.org/tracker/CVE-2026-119379) | SQLite session extension | No | Crafted changesets can corrupt memory. SESSION is compiled in, but no changeset ingestion path exists. |
| [CVE-2026-16742](https://security-tracker.debian.org/tracker/CVE-2026-16742) | systemd-homed | No | Affected daemon is absent from both container filesystems; only related libraries are installed. Future Ubuntu host requires its own review. |
| [CVE-2026-9538](https://security-tracker.debian.org/tracker/CVE-2026-9538) | Perl Archive::Tar | No | Malicious tar sizes can exhaust memory; the affected Perl module is absent. Backup uses Python tarfile. |
| [CVE-2026-76642](https://security-tracker.debian.org/tracker/CVE-2026-76642) | util-linux mount hooks | No | Privileged post-mount operations can run after helper failure; workflow performs no such operation and lacks SYS_ADMIN. |
| [CVE-2026-78408](https://security-tracker.debian.org/tracker/CVE-2026-78408) | util-linux `nsenter` | No | Privileged cgroup entry can leak authority; no privileged namespace entry or host cgroup access is provided. |
| [CVE-2026-78409](https://security-tracker.debian.org/tracker/CVE-2026-78409) | util-linux `X-mount.subdir` | No | Symlink traversal in authorized privileged mounts; no application mount capability or relevant fstab workflow. |
| [CVE-2026-78410](https://security-tracker.debian.org/tracker/CVE-2026-78410) | util-linux restricted bind mounts | No | Replaceable fstab source can redirect privileged operations; no such container operation is authorized. |

Installed families: ncurses `6.5+20250216-2`; libacl `2.3.2-2+b1`; SQLite `3.46.1-7+deb13u2`; systemd libraries `257.13-1~deb13u1`; perl-base `5.40.1-6+deb13u1`; util-linux `2.41.5-0+deb13u1`. OpenSSL is `3.5.9-1~deb13u1` in the application and `3.5.7-1~deb13u3` in Qdrant. Exact binary-package occurrences and available upstream/unstable versions remain in [4C triage](evidence/jtp-fs-4c/vulnerability-triage.json).

## Controls, residual risk and demonstration conditions

Existing controls: zero inbound security-group rules; no SSH opening; SSM-only operator access; UI bound to host loopback; no API/Qdrant host ports; internal application network; separate Qdrant read/write keys; UID 10001; dropped capabilities; no-new-privileges; read-only roots and API data; no Docker socket/device mounts; file-mounted secrets; immutable image IDs with pulling disabled; bounded logs; encrypted EBS and private encrypted/versioned S3; verified backup restoration.

The principal retained risk is vulnerable SQLite code despite no intended input path. These controls reduce exposure, not vulnerability severity. Host/root or authorized operator compromise can reach secrets/data; package presence may gain new exposure after a workflow change. Same-host Qdrant HTTP is not TLS; the UI bridge permits egress; application access has no independent multi-user authentication. Host/AMI, effective IAM/SSM controls and actual EC2 capacity remain untested.

I recommend accepting the exception **only if the owner explicitly chooses to do so**, for one trusted operator, these fixed images, cached public SEC data and a recorded end date. Stop after each session and retire the deployment at the agreed end or 60 running hours. Reassess on a new material advisory, supported patch, image/configuration change or any request to broaden access. No public URL, untrusted uploads, live cloud SEC ingestion, paid providers or production claim are included.

## Exact tested release

Sanitized release checkpoint: **`8aaff225757bf9b6729cfb276bdadc51ee5ad558`**; application/image implementation: **`05d433a4f3742239badb7456c3b4e4a3446c10a7`**. Both images are Linux ARM64, serving as UID 10001. These are local OCI identities, not claimed published registry images; save/load and the host verifier must preserve them.

```text
Application index: sha256:ad2ab6e9c83a12b75681835283f479846c858e784904b2bc00d9e1e3ce437751
Application config: sha256:7aa1eb7a6471e35891e92918c2f7ebe091454890c01f53dcde533fb6130658d6
Qdrant index:     sha256:f10c11bbc1f74a2c6b4a7ccd09a62a6975899bd6761a6a998983abd5ef1096d4
Qdrant config:    sha256:704c902db8c55b2a5baa849f2c12e946f604c833381f85072c3c8506e0000541
```

[Release lock](../deploy/release-images.json) contains all filesystem layer IDs. The original local demo and release candidates remain preserved; this record does not promote, rebuild or restart them.

## Final resources and 60-hour estimate

One stack in **ap-south-1 / Mumbai**:

- Ubuntu 24.04 ARM64 **t4g.medium**, 2 vCPU / 4 GiB, standard CPU credits, IMDSv2; one **30 GB encrypted gp3 root volume**.
- One VPC, subnet, route table/default route, internet gateway and associations; zero-ingress security group; one auto-assigned public IPv4 for outbound SSM/download access. A public IP does **not** mean public application access.
- One least-privilege instance role/profile, private encrypted/versioned S3 artifact/backup bucket and bucket policy, fixed-port SSM tunnel document and restricted UI-operator policy. Separate existing authorized maintainer identity; no static AWS keys.
- Docker Compose on the instance. No NAT gateway, load balancer, ECR, managed database, paid AI provider or paid observability service.

| Cost assumption | USD |
|---|---:|
| EC2: 60 × $0.0224/hour | 1.344 |
| IPv4: 60 × $0.005/hour | 0.300 |
| 30 GB gp3 retained for one month | 2.736 |
| 6 GB average S3 retained for one month | 0.150 |
| 1,000 S3 PUT/LIST + 10,000 GET | 0.009 |
| **Estimated total** | **4.539 ≈ $4.54** |

Uses the accepted **28 November AWS price snapshot**, not a new billing quote. Storage is conservatively retained for a month even with only 60 compute hours. Taxes, currency conversion, unexpected transfer and extra retained versions/resources are excluded; this is not a spending cap. No separate EC2 Session Manager charge is assumed. [Cost evidence and sources](../docs/aws-costs.md), [AWS Mumbai EC2/EBS rates](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonEC2/current/ap-south-1/index.csv), [AWS Mumbai S3 rates](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonS3/current/ap-south-1/index.csv).

## Steps only after both explicit authorizations

Execute the existing [deployment runbook](../docs/aws-deployment.md) in this order; its commands are the operational source of truth. No command below has been executed against AWS for this record.

1. Record both approvals, intended account, risk owner and end date. Sign in with the authorized SSO profile; run `aws sts get-caller-identity` with `AWS_REGION=ap-south-1`. Recheck vendor/price changes only if the authorization occurs later; reopen the gate for material changes rather than repeating unchanged local tests.
2. Resolve the Canonical Ubuntu 24.04 ARM64 AMI through the regional SSM public parameter; verify owner `099720109477`, architecture and host security status. Validate `deploy/aws-stack.json`; create and inspect its change set. Execute **only** the approved resource list. Record instance, bucket and tunnel-document outputs.
3. Export the exact sanitized release commit and tested image IDs; hash source, image and verified offline-bootstrap archives. Upload only those approved artifacts to private S3. Never include original Git history, `.env` or secrets.
4. Enter the authorized SSM maintainer session; verify ARM64 and SSM Agent. Install the pinned Docker setup using `deploy/setup-ubuntu.sh`; review host packages, disk/RAM and containerd image-store support. Load the archives and run `sudo python3 /opt/finsight/current/deploy/verify_images.py`. Stop on any mismatch.
5. Install `deploy/deployment.env.example` privately, retaining its exact image IDs; generate **new** cloud Qdrant keys using the existing echo-suppressed secret procedure. Preserve the authorized SEC identity privately. Configure no optional providers.
6. Start Qdrant; restore into empty data storage; run offline `python -m finsight.lifecycle` with API/UI stopped; start API/UI using `up -d --no-build --wait`. Verify 10 cache checks, 7 numerical cases, 27 citations, 18 HTTP checks, Qdrant permissions, readiness and loaded/running image identities. These are necessary **new-host checks**, not a rerun of the remediation cycle.
7. Verify actual security-group rules, loopback-only publication and effective IAM restrictions; attach the restricted UI policy only to the intended operator. Test off-host backup download/restoration before treating cloud recovery as verified. Enable the supplied systemd service after successful preparation.
8. Open only the fixed UI SSM tunnel: `AWS_PROFILE=finsight-ui aws ssm start-session --target "$INSTANCE_ID" --document-name "$TUNNEL_DOC" --parameters 'localPortNumber=["8511"]'` using the UI operator profile. Browse `http://127.0.0.1:8511`; this local port avoids the preserved demo on 8510. Instance-side port remains 8501. Record runtime hours and stop after the session.

## Shutdown and cleanup

**After each session:** close the SSM tunnel, then in the maintainer session run `sudo systemctl stop finsight`. From the authorized operator computer run `aws ec2 stop-instances --instance-ids "$INSTANCE_ID"`, then `aws ec2 wait instance-stopped --instance-ids "$INSTANCE_ID"`. Closing the tunnel alone does not stop billing. EBS/S3 remain billable; the auto-assigned public IP is released on instance stop.

**At final retirement:** verify the backup and decide retention first. Detach the stack-created UI policy if attached. Run `aws cloudformation delete-stack --stack-name "$STACK"`, then `aws cloudformation wait stack-delete-complete --stack-name "$STACK"` in the approved account/region. This terminates EC2 and deletes its root volume. The S3 bucket is deliberately **retained and still billable**. Delete all versions/delete markers and the bucket only with explicit data-destruction authorization; a simple recursive delete does not remove version history. Check billing/resources for retained storage or failed deletion. Never apply these commands to local Docker volumes or the private development repository.

## Verification, ownership and next task

**Earlier accepted 4C evidence, not rerun here:** 179 native and 179 ARM64 tests; 18 HTTP, 10 cache, 7 numerical and 27 citation checks; authentication, outage/recovery, backup/restore; zero critical/fixable-high findings, 13 triaged unpatched high IDs. Full [handoff](milestone-jtp-fs-4c.md).

**Fresh for this record:** reviewed all 13 vendor pages; read the locked images, CloudFormation template and runbook; `git status --short` was empty at start; `git rev-parse HEAD` matched the release above. Read-only `docker image inspect <both index IDs> --format '{{.Id}} {{.Os}}/{{.Architecture}} {{.Config.User}}'` confirmed both ARM64/UID-10001 candidates; `docker ps --filter name=finsight-local --format '{{.Names}} {{.Status}}'` showed all three original demo services healthy. No build, scan, test-suite rerun, service restart or AWS call occurred.

Document checks verified all 13 IDs, four image digests, local links, unchanged implementation and zero private-value/pattern findings. The focused privacy helper initially used system Python without Pydantic; rerunning with the existing project venv passed, without installing anything. `git diff --check` passed.

Only this Markdown decision record is created. No functions, endpoints, database schemas, dependencies, deployment configuration or application code change. Codex authored the record; no independently user-written implementation is claimed. Learner/interview assessment remains deferred. **Next single task:** obtain separate explicit risk acceptance and resource/cost authorization; no development/deployment milestone starts automatically.

## Evidence Needed for Verification

Record the two authorizations, risk owner, account and end date. After authorization, retain the AMI/change-set identifiers, image verification output, actual IAM/SSM/network checks, new-host integrity/smoke results, off-host restore evidence and final shutdown/billing confirmation. None of those future cloud results is claimed here.
