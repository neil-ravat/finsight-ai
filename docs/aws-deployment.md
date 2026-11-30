# Private AWS deployment preparation

**Status: configuration prepared and locally tested; not deployed.** Do not execute the resource-creation commands until explicit AWS authorization and acceptance of the retained advisories in the [current correction security assessment](../reports/evidence/review-corrections/security-assessment.json). The tested candidates have no critical or fixable high findings, but 13 distinct unpatched high advisory IDs remain. A working local demonstration is not a security clearance.

## Target and architecture

Selected target: Ubuntu **24.04 LTS ARM64**, EC2 **t4g.medium** (AWS Graviton2, two vCPUs, 4 GiB), **30 GB encrypted gp3** root storage in **ap-south-1**. Both application and Qdrant images must be `linux/arm64`; AMD64 images cannot simply be loaded and assumed compatible. Local Linux ARM64 builds, tests, restoration and HTTP checks provide application evidence. The actual Ubuntu kernel, SSM, IAM, EBS and Graviton host remain untested until approved provisioning. See [cost assumptions](aws-costs.md).

```mermaid
flowchart LR
    O[Authorized operator: AWS CLI and Session Manager plugin] -->|Authenticated TLS session| S[AWS Systems Manager]
    S <-->|Agent outbound HTTPS; no inbound rules| H
    subgraph V[VPC: one subnet with outbound internet route]
        H[Ubuntu EC2 ARM64: 4 GiB; IMDSv2] -->|Loopback 8501 tunnel| U[Streamlit]
        subgraph C[Internal Compose research network]
            U -->|api:8000| A[FastAPI]
            A -->|Read key| Q[Qdrant]
            P[Offline preparation] -->|Write key| Q
            P -->|Exclusive storage lock| D[(Encrypted EBS: data volume)]
            A -->|Read-only data mount| D
            Q --> QV[(Separate vector volume on EBS)]
        end
        U -.-> F[UI-only frontend bridge]
    end
    H -->|HTTPS; prefix-limited role| B[Private encrypted versioned S3: artifacts and backups]
```

The instance has an auto-assigned public IPv4 solely to reach public SSM/package/S3 endpoints without a NAT gateway. The security group permits **no inbound traffic**, including SSH, HTTP, API, UI and Qdrant. Only UI binds the host's `127.0.0.1:8501`; there are no API/Qdrant host mappings. SSM forwards an operator's local port to this loopback UI port. There is no public application URL.

## Files and policy

`deploy/aws-stack.json` defines the VPC, subnet, route/IGW, security group, instance/profile, private S3 bucket and restricted UI tunnel document/policy. No secret or UserData payload is embedded. `deploy/compose.ec2.yaml` adds explicit ARM64 image content IDs, bounded local logs and restart policies while inheriting the tested security settings. `deploy/compose.backup.yaml` adds an explicitly provisioned protected host backup mount. `deploy/finsight.service` starts only prepared data and uses existing images; it never builds or ingests at boot.

The EC2 role has only five Session Manager channel/information actions plus `GetObject` for this bucket's `artifacts/` and `backups/`, and `PutObject`/`AbortMultipartUpload` for `backups/`. It cannot enumerate all buckets, delete archives, fetch application credentials or provision resources. The required SSM channel APIs use resource `*` because they do not support instance-level resource scoping. IMDSv2 is required and its hop limit is one; do not mount host AWS credentials into containers. This limits bridge-container access to the instance role, but does not protect against a host administrator or Docker-socket access.

The UI operator managed policy is created **unattached**. An administrator must attach it to the intended IAM Identity Center/role identity after review. It enforces the Session Manager document-access check and allows starting only this instance's fixed-port UI tunnel and managing that principal's sessions. The tunnel document fixes the remote port at 8501; it does not grant an arbitrary remote-host tunnel or shell. Host setup/maintenance requires a separate trusted maintainer identity with explicitly reviewed shell/instance lifecycle permissions; no administrator policy or long-lived access key is shipped. Account policies, SCPs and actual SSM session authorization still require cloud verification. Port-forwarding session contents are not Session Manager command logs; do not claim complete session auditing.

The S3 bucket blocks all public access, enforces TLS, encrypts with SSE-S3, enables versioning and is retained on stack deletion. Backups expire after 30 days, older versions after 7; this is not Object Lock or immutable backup. Root EBS uses AWS-managed encryption, not an extra customer KMS key. Root EBS is deleted on instance termination, making verified off-host backup essential.

| Component | Outbound access needed |
|---|---|
| Host SSM Agent | HTTPS 443 to regional SSM/ssmmessages endpoints. |
| Host maintenance/artifact transfer | HTTPS 443 to Docker/Ubuntu/AWS endpoints; HTTP 80 for signed Ubuntu repository downloads. Host DNS/time use AWS-provided resolver/time facilities. |
| API, Qdrant, preparation | None for this cached workflow. Internal Compose network has no normal internet route. |
| UI | None required for core research; its frontend bridge permits outbound traffic within host policy. It receives no secrets. |
| Operator computer | AWS/SSO/SSM HTTPS; initial approved package/model acquisition outside the offline deployment path. |

SG egress allows TCP 80/443 to IPv4 internet addresses; it is not domain filtering. No AWS access keys, SEC identity or provider keys are sent in container environment values. Containers do not mount the Docker socket. UFW alone is not a reliable guard for Docker-published ports; the loopback binding and zero-ingress security group are explicit controls.

## Exact authorization-boundary commands

**Not executed in JTP-FS-4B.** After approval of the resource plan and security gate, run on the operator computer with AWS CLI v2 and Session Manager plugin installed. Use an existing authorized SSO profile; do not create access keys for this workflow.

```sh
export AWS_PROFILE=finsight-maintainer
export AWS_REGION=ap-south-1
export STACK=finsight-private
aws sso login --profile "$AWS_PROFILE"
aws sts get-caller-identity
AMI_ID=$(aws ssm get-parameter \
  --name /aws/service/canonical/ubuntu/server/24.04/stable/current/arm64/hvm/ebs-gp3/ami-id \
  --query Parameter.Value --output text)
aws ec2 describe-images --image-ids "$AMI_ID" \
  --query 'Images[].{Id:ImageId,Owner:OwnerId,Arch:Architecture,Name:Name,Root:RootDeviceName}'
```

These read the intended account and resolve the official regional image. Verify Canonical owner **099720109477**, `arm64`, Ubuntu 24.04 and root `/dev/sda1`; record the exact AMI ID before proceeding. Dynamic `current` is used only to discover the image, not to silently replace an existing deployment.

```sh
aws cloudformation validate-template --template-body file://deploy/aws-stack.json
aws cloudformation create-change-set --stack-name "$STACK" \
  --change-set-name initial-reviewed --change-set-type CREATE \
  --template-body file://deploy/aws-stack.json --capabilities CAPABILITY_IAM \
  --parameters ParameterKey=UbuntuAmiId,ParameterValue="$AMI_ID"
aws cloudformation wait change-set-create-complete --stack-name "$STACK" --change-set-name initial-reviewed
aws cloudformation describe-change-set --stack-name "$STACK" --change-set-name initial-reviewed
# Execute only the reviewed, authorized change set; this starts billable resources.
aws cloudformation execute-change-set --stack-name "$STACK" --change-set-name initial-reviewed
aws cloudformation wait stack-create-complete --stack-name "$STACK"
aws cloudformation describe-stacks --stack-name "$STACK" --query 'Stacks[0].Outputs'
```

`validate-template` is service-side syntax validation. `create-change-set` prepares a resource change for review; it is not a preview of all security behavior. `execute-change-set` creates resources and starts charges. `CAPABILITY_IAM` acknowledges the specified roles/policy; it is not permission to use arbitrary administrative policies. Save the returned InstanceId, BucketName and UiTunnelDocument as `INSTANCE_ID`, `BUCKET` and `TUNNEL_DOC`. No commands above were run during this milestone.

## Transfer the audited release and offline corpus

The current cloud-preparation branch is local, so cloning public `main` would not retrieve it. Use a source archive from the reviewed **sanitized** commit. Never copy the original development `.git`, `.env` or its history. Example, after explicit residual-risk acceptance and AWS authorization:

```sh
RELEASE=$(git rev-parse HEAD)
mkdir -p .private/release
git archive --format=tar.gz --output ".private/release/source-$RELEASE.tar.gz" "$RELEASE"
python3 deploy/verify_images.py
APP_IMAGE=$(python3 -c 'import json; print(json.load(open("deploy/release-images.json"))["application"]["reference"])')
VECTOR_IMAGE=$(python3 -c 'import json; print(json.load(open("deploy/release-images.json"))["qdrant"]["reference"])')
docker save "$APP_IMAGE" "$VECTOR_IMAGE" | gzip > .private/release/images.tar.gz
shasum -a 256 ".private/release/source-$RELEASE.tar.gz" .private/release/images.tar.gz
aws s3 cp ".private/release/source-$RELEASE.tar.gz" "s3://$BUCKET/artifacts/source-$RELEASE.tar.gz" --sse AES256 --only-show-errors
aws s3 cp .private/release/images.tar.gz "s3://$BUCKET/artifacts/images-$RELEASE.tar.gz" --sse AES256 --only-show-errors
```

`git archive` contains tracked source only and no Git objects. `docker save` exports the exact tested images; this avoids a memory-heavy build on the 4 GiB host. `gzip` compresses; SHA-256 detects transfer mismatch. Record hashes in the release record and compare after download. Export the verified off-volume archive through its owner UID into a private operator-owned file; set `BACKUP_DIR` to its protected host directory and `BACKUP_NAME` to the verified archive name:

```sh
umask 077
docker run --rm --network none \
  --mount "type=bind,source=$BACKUP_DIR,target=/backups,readonly" \
  "$APP_IMAGE" python -c 'import shutil,sys; shutil.copyfileobj(open(sys.argv[1],"rb"),sys.stdout.buffer)' \
  "/backups/$BACKUP_NAME" > .private/release/bootstrap.tar.gz
(cd .private/release && shasum -a 256 bootstrap.tar.gz > bootstrap.sha256)
aws s3 cp .private/release/bootstrap.tar.gz "s3://$BUCKET/artifacts/bootstrap.tar.gz" --sse AES256 --only-show-errors
aws s3 cp .private/release/bootstrap.sha256 "s3://$BUCKET/artifacts/bootstrap.sha256" --sse AES256 --only-show-errors
```

Compare the exported hash with the verified original before upload. The redirected stream is a file, never terminal output. This archive contains SEC sources, models and DuckDB, but no credentials or Qdrant server database. The source archive alone cannot initialize the corpus. Do not place secrets in S3 deployment artifacts.

Use a separately authorized maintainer shell: `aws ssm start-session --target "$INSTANCE_ID"`. In that shell, `uname -m` must report `aarch64`. Verify the preinstalled Ubuntu SSM snap is active with `sudo systemctl status snap.amazon-ssm-agent.amazon-ssm-agent.service`. If the node never registers, inspect instance role, subnet route, DNS and outbound HTTPS; do not open port 22 to bypass diagnosis. SSM/Ubuntu installation is a remaining cloud validation step.

Bootstrap source transfer requires AWS CLI on the host: `sudo apt-get update` then `sudo apt-get install -y awscli`. These use signed Ubuntu package metadata. Inside the maintainer shell set the returned nonsecret `BUCKET` and approved `RELEASE`, then:

```sh
sudo install -d -m 0700 /var/lib/finsight-staging
sudo aws s3 cp "s3://$BUCKET/artifacts/source-$RELEASE.tar.gz" /var/lib/finsight-staging/source.tar.gz --region ap-south-1 --only-show-errors
sudo sha256sum /var/lib/finsight-staging/source.tar.gz
sudo install -d -m 0755 "/opt/finsight/releases/$RELEASE"
sudo tar -xzf /var/lib/finsight-staging/source.tar.gz -C "/opt/finsight/releases/$RELEASE"
sudo bash "/opt/finsight/releases/$RELEASE/deploy/setup-ubuntu.sh"
sudo ln -sfn "/opt/finsight/releases/$RELEASE" /opt/finsight/current
sudo aws s3 cp "s3://$BUCKET/artifacts/images-$RELEASE.tar.gz" /var/lib/finsight-staging/images.tar.gz --region ap-south-1 --only-show-errors
sudo sha256sum /var/lib/finsight-staging/images.tar.gz
sudo sh -c 'gzip -dc /var/lib/finsight-staging/images.tar.gz | docker load'
sudo python3 /opt/finsight/current/deploy/verify_images.py
```

Compare each hash with the independent release record **before** extraction/loading. `install -d` creates directories with explicit permissions; `tar -C` selects an empty versioned destination. `ln -sfn` switches only the release pointer. Preserve prior release directories for rollback. Do not rerun this against a nonempty release directory with unreviewed input.

Read `APP_IMAGE` from `/opt/finsight/current/deploy/release-images.json` in the host shell as shown above before using it in the secret-initialization command. The deployment uses local OCI image index IDs (`sha256:...`), not unpublished registry references. A digest-only `docker save` archive loads by image ID and may not restore repository-name aliases on a fresh host. The load check requires the image ID to survive transfer; if it fails, stop instead of falling back to a tag or pulling an image. [Docker 29 uses the containerd image store by default on fresh installations](https://docs.docker.com/engine/storage/containerd/); older image stores may not preserve the OCI index. The selected setup and this check make that an explicit host validation boundary.

The setup script rejects non-Ubuntu-24.04/non-ARM64 hosts, configures Docker's signed apt repository, installs exact documented Docker package versions, starts Docker and creates protected directories. `set -euo pipefail` stops on failed commands, unset variables and failed pipelines. `chmod` controls permissions; `systemctl enable --now` enables boot startup and starts the daemon. `docker version`, `docker compose version`, `docker info`, `df -h /` and `free -h` verify engine/plugin, architecture/resources, free storage and RAM. It does not add users to the Docker group, disable the firewall, fetch live filings or start the application. Host packages beyond the pinned Docker set must be recorded/reviewed after installation; the script has been syntax-checked, not executed on EC2.

## Private secrets and first start

Copy the safe deployment settings with `sudo install -m 0600 /opt/finsight/current/deploy/deployment.env.example /etc/finsight/deployment.env`. Use `sudoedit` to set the exact audited image tags; values here are paths/tags, not credentials. The fixed UI tunnel expects host port 8501.

Generate fresh cloud vector keys; do not reuse local keys or place secret values in shell arguments, UserData, Git, Compose files or logs. In a trusted maintainer terminal, create a temporary literal identity file with echo-suppressed input:

```sh
sudo python3 -c 'import getpass,json,os; os.umask(0o077); value=getpass.getpass("Authorized SEC User-Agent (hidden): "); f=open("/run/finsight-identity.env","x"); f.write("SEC_USER_AGENT="+json.dumps(value)+"\n"); f.close()'
sudo install -d -m 0700 /etc/finsight/secrets
sudo docker run --rm --network none --user 0:0 \
  --mount type=bind,source=/run/finsight-identity.env,target=/input/private.env,readonly \
  --mount type=bind,source=/etc/finsight/secrets,target=/output \
  "$APP_IMAGE" python scripts/container_secrets.py \
  --env-file /input/private.env --output /output
sudo rm /run/finsight-identity.env
```

The generator validates identity, generates two random keys, refuses existing secret files, and prints no values. The temporary root container initializes files only; serving remains UID 10001. Secret files are 0444 under a root-only 0700 host directory because Compose file secrets do not remap ownership. Never move them into a traversable shared directory. If generation fails, still remove the temporary `/run` file and inspect only safe error metadata. Do not enable shell tracing or record the credential-entry terminal. Credentials cannot be guaranteed private against a privileged host/operator; that is the trusted boundary.

Download and verify the bootstrap archive. The sidecar must name `bootstrap.tar.gz`; also compare it with the independently retained release record:

```sh
sudo aws s3 cp "s3://$BUCKET/artifacts/bootstrap.tar.gz" /var/backups/finsight/bootstrap.tar.gz --region ap-south-1 --only-show-errors
sudo aws s3 cp "s3://$BUCKET/artifacts/bootstrap.sha256" /var/backups/finsight/bootstrap.sha256 --region ap-south-1 --only-show-errors
sudo sh -c 'cd /var/backups/finsight; sha256sum -c bootstrap.sha256'
sudo chown 10001:10001 /var/backups/finsight/bootstrap.tar.gz
sudo chmod 0600 /var/backups/finsight/bootstrap.tar.gz
```

The directory was created mode 0700 for UID 10001. Define a shell helper on the host:

```sh
cd /opt/finsight/current
dc() { sudo docker compose --env-file /etc/finsight/deployment.env -f compose.yaml -f deploy/compose.ec2.yaml "$@"; }
dc up -d --no-build --wait qdrant
sudo docker compose --env-file /etc/finsight/deployment.env -f compose.yaml -f deploy/compose.ec2.yaml -f deploy/compose.backup.yaml run --rm prepare python -m finsight.backup restore /backups/bootstrap.tar.gz
dc run --rm prepare python -m finsight.lifecycle
dc up -d --no-build --wait api ui
dc exec -T ui python scripts/smoke_demo.py --api-url http://api:8000 --ui-url http://127.0.0.1:8501 --output /tmp/http.json
sudo install -m 0644 deploy/finsight.service /etc/systemd/system/finsight.service
sudo systemctl daemon-reload
sudo systemctl enable --now finsight
```

`up --no-build` uses loaded, tested images. `run` has no `--no-build` option; it uses existing images without `--build`, and the deployment override sets `pull_policy: never`. Restore requires an empty volume and invalidates readiness; preparation verifies sources/index and republishes the generation. `--wait` waits for health, not just process creation. The helper keeps project/config selection consistent. Systemd reload reads the new unit; enabling it resumes the prepared stack at boot. `unless-stopped` restarts a crashed process but not an unhealthy running process; monitor `/ready`, inspect logs, and resolve the cause.

From the authorized operator computer, after policy attachment:

```sh
AWS_PROFILE=finsight-ui aws ssm start-session --target "$INSTANCE_ID" --document-name "$TUNNEL_DOC" \
  --parameters 'localPortNumber=["8510"]'
```

Open `http://127.0.0.1:8510` locally while the tunnel remains running. A different local port can avoid conflicts; the instance-side UI remains fixed at 8501. `Ctrl-C` closes the tunnel, not the server. `/health` is liveness; `/ready` reports financial/keyword/semantic capabilities. A vector outage can leave keyword/facts usable while readiness is 503/degraded; never interpret liveness alone as correctness.

## Maintenance, off-host backup and rollback

Only one writer is allowed. Stop the systemd unit before maintenance so it does not conflict with manual commands, then start Qdrant alone. No cloud live SEC path has been enabled: lifecycle uses **offline** cached inputs and requires the existing source/model cache. Do not attach preparation to the frontend network to fetch newer data.

```sh
sudo systemctl stop finsight
dc up -d --no-build --wait qdrant
BACKUP=$(date -u +%Y%m%dT%H%M%SZ).tar.gz
sudo docker compose --env-file /etc/finsight/deployment.env -f compose.yaml -f deploy/compose.ec2.yaml -f deploy/compose.backup.yaml run --rm prepare sh -c 'umask 077; exec python -m finsight.backup backup "$1"' sh "/backups/$BACKUP"
sudo sh -c 'cd /var/backups/finsight; sha256sum "$1" > "$1.sha256"; chmod 0600 "$1.sha256"' sh "$BACKUP"
sudo aws s3 cp "/var/backups/finsight/$BACKUP" "s3://$BUCKET/backups/$BACKUP" --region ap-south-1 --sse AES256 --only-show-errors
sudo aws s3 cp "/var/backups/finsight/$BACKUP.sha256" "s3://$BUCKET/backups/$BACKUP.sha256" --region ap-south-1 --sse AES256 --only-show-errors
dc run --rm prepare python -m finsight.lifecycle
sudo systemctl start finsight
```

The bind mount is outside the primary named volume, but the host backup directory still shares the instance's EBS failure domain. The encrypted versioned S3 upload provides the separate off-host destination. It is not verified until downloaded, checksum-checked and restored. Date-based names avoid replacement; `umask 077` makes archives private. Never use `set -x`, upload `/etc/finsight`, or put credentials in the archive. Bucket lifecycle is retention policy, not evidence that restoration works.

Restore into a disposable project before replacing serving storage: download a selected archive and sidecar, check `sha256sum -c`, then use the same restore/preparation commands with `-p finsight-recovery`. Run health, cache, financial/citation and HTTP checks there; use a different loopback UI port if the original still serves. Keep original volumes until recovery is accepted. The JTP-FS-4C local test repeated this separation with the patched images; S3 upload/download itself remains untested.

For a code-only rollback: stop the unit, restore `/opt/finsight/current` to the previous reviewed release directory, restore its matched `deploy/release-images.json` and exact digest references in `/etc/finsight/deployment.env`, then start and run readiness/HTTP checks. Do not roll back data blindly. If the generation changed or is incompatible, restore the matched archive into new volumes, validate it, then switch project/settings while retaining the original. No financial schema migration is introduced here. Never replace DuckDB files while serving, share embedded Qdrant storage with the server, or use `down -v` as a restart command.

## Shutdown and cleanup after approval

`sudo systemctl stop finsight` stops services without deleting volumes. From the operator, `aws ec2 stop-instances --instance-ids "$INSTANCE_ID"` stops compute charges after shutdown; EBS/S3 remain billable. `aws ec2 start-instances --instance-ids "$INSTANCE_ID"` resumes compute billing; verify SSM, systemd and readiness before use. These are future commands, not actions taken here.

Before permanent cleanup, verify an off-host restore and explicitly decide whether data is being retained. `aws cloudformation delete-stack --stack-name "$STACK"` followed by `aws cloudformation wait stack-delete-complete --stack-name "$STACK"` deletes the instance/root EBS/network/IAM resources. Detach the generated operator policy first if attached, or IAM deletion may fail. The bucket is deliberately **retained and still billable**. Record its name and remove all object versions/delete markers and then the bucket only with explicit data-destruction authorization; plain `aws s3 rm --recursive` does not remove every version. Review the billing console for retained buckets, volumes, snapshots, addresses and failed stack resources. No automatic destructive cleanup is shipped.

## Official references

[Docker on Ubuntu and firewall behavior](https://docs.docker.com/engine/install/ubuntu/), [Canonical Ubuntu AMI discovery](https://ubuntu.com/aws/docs/aws-how-to/instances/find-ubuntu-images/), [minimal Session Manager instance permissions](https://docs.aws.amazon.com/systems-manager/latest/userguide/getting-started-create-iam-instance-profile.html), [Session Manager sessions and port forwarding](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-working-with-sessions-start.html), [EC2 metadata options](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-instance-metadata-options.html), [Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/). The guide explains operating commands; learner assessments are deferred until the implementation sprint is complete.
