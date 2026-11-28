# JTP-FS-4B security review and deployment gates

**Cloud deployment is blocked pending image vulnerability triage/remediation and explicit resource authorization.** Functional tests passed; the current images are not declared secure or production-ready. No image/dependency upgrade was silently substituted for the accepted local baseline.

## What was actually examined

On 28 November 2026, Trivy **0.76.2** from its official release was downloaded to an ignored local tools directory and its release checksum verified. The vulnerability database reports update time **2026-11-28T13:03:49.996234356Z**. OS, Python packages and detectable binary/lock metadata were scanned in the actual local application and selected ARM64 Qdrant images. The selected application image's filesystem layers equal those of the scanned accepted image. Trivy's exit 0 means the scan completed; it does **not** mean no vulnerabilities.

| Image/component | Critical | High | Medium | Low | Unknown |
|---|---:|---:|---:|---:|---:|
| Application Debian 12 packages | 9 | 70 | 174 | 133 | 25 |
| Application system pip | 0 | 0 | 4 | 1 | 0 |
| Bundled uv Rust binary metadata | 1 | 5 | 9 | 7 | 0 |
| Qdrant Debian 13 packages | 0 | 56 | 106 | 82 | 15 |
| Qdrant bundled Node package metadata | 0 | 6 | 2 | 0 | 0 |
| Qdrant Cargo metadata | 0 | 0 | 1 | 5 | 0 |

Counts are **package/advisory occurrences**, not distinct CVEs, reachable exploits or independently confirmed vulnerabilities. Full finding IDs, installed/fixed versions, status and source URLs are retained in `reports/evidence/jtp-fs-4b/vulnerability-summary.json`. The application totals 85 high/critical occurrences; Qdrant 62 high occurrences. No severity was suppressed to make a gate pass.

Examples needing review: application `libgnutls30` **3.7.9-2+deb12u5**, with a reported fix at **3.7.9-2+deb12u7** for CVE-2026-33845; `quinn-proto` **0.11.14** embedded in uv, fixed at **0.11.15** for GHSA-4w2j-m93h-cj5j; and uv's reported `zip` **8.1.0** dependency with a critical advisory/fix **9.0.5**. The [Debian tracker](https://security-tracker.debian.org/tracker/CVE-2026-33845) and [upstream advisory](https://github.com/quinn-rs/quinn/security/advisories/GHSA-4w2j-m93h-cj5j) support the first two version findings. Context matters: a build/download tool bundled into a serving image is not automatically an exposed network endpoint. That limits an exploitability claim; it does not erase the finding.

A separate current OSV query covered **137 locked name/version pairs**, including all **66 installed application-venv packages**. It reported no advisory matches for those installed 66; findings were in uninstalled `diskcache 5.6.3` and the older-Python `soupsieve 2.10` branch. This does not contradict Trivy's system pip findings outside the venv, OS findings or binary metadata. OSV/Trivy are bounded known-advisory matching, not proof of absence or a penetration test. The future Ubuntu host and Docker installation were not live-scanned on EC2.

## Required gate before executing the AWS change set

1. Review the recorded high/critical findings against upstream/vendor advisories and actual runtime paths. Do not mark every occurrence exploitable or harmless by assumption.
2. Build candidate patched, digest-pinned base images and Qdrant inputs; remove unnecessary build tools from serving images where justified. Keep the original accepted tags/checkpoint available. Do not run a blanket dependency upgrade or modify financial logic.
3. Re-run architecture builds, the 179 regression cases, HTTP/cache/numerical/citation checks, Qdrant authentication and restore verification on the exact candidates. Re-scan with a current database. Any remaining high/critical exception needs an explicit, documented rationale and owner before approval.
4. Verify the selected Ubuntu AMI/Docker package security status, account/IAM policy behavior, SSM availability and the intended regional price estimate. These cloud checks are not yet completed.
5. Obtain explicit resource/cost authorization. Only then execute the reviewed change set. This milestone did not run AWS account API calls, create a change set, create resources, push Git or enable providers.

This is a review/remediation gate, not an instruction to create resources now. Read [deployment steps](aws-deployment.md) and [costs](aws-costs.md) with it.

## Privacy and network boundaries

Known private identity/key scanning and the existing M09 pattern audit cover current tracked/staged files and local Git objects. A real Docker build-context export confirmed 53 allowed files and zero known secret/private-file matches. Deployment files and the audit cache do not enter application images. Secrets are file-mounted only to recipient services; UI receives none. Container logs from the restored stack were scanned in memory for the actual local SEC identity/contact and vector keys, with zero matches. Reports contain counts/results, not secrets. Privileged host administrators can read mounted secrets; the system does not claim protection from its trusted operator.

No inbound SG rules, no SSH key pair, loopback UI only, private Qdrant authentication, IMDSv2 with hop limit one, prefix-limited S3 access, TLS-enforced private/versioned backup storage and non-root/read-only containers are concrete prepared controls. The restricted UI policy explicitly enforces `ssm:SessionDocumentAccessCheck`; a separate maintainer role is required for shells. Effective AWS policies and SSM tunnels remain to be tested after authorization. [AWS documents the session-document access condition](https://docs.aws.amazon.com/service-authorization/latest/reference/list_ssm.html).

The host must have outbound SSM and maintenance connectivity. API/Qdrant/preparation remain on the internal network; offline preparation has **no tested live SEC cloud ingestion path**. The UI frontend bridge can egress and has no credentials. SSM protects operator transport; HTTP inside the same-host Docker bridge is not application TLS. No public exposure, enterprise SSO inside the application, cross-host encryption or production readiness is claimed.
