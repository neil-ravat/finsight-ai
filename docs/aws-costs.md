# AWS cost estimate — Mumbai, 28 November 2026

Planning region: **ap-south-1 (Mumbai)**, chosen for the operator's region. No account resources were created. These are USD estimates from the public AWS price lists retrieved for this milestone, not a bill or a guaranteed future price. Recheck before authorization; taxes, exchange rates, credits and discounts are excluded.

| Resource | Verified unit rate | Planning quantity | Estimated monthly USD |
|---|---:|---:|---:|
| Linux t4g.medium, shared On-Demand | $0.0224/hour | 730 hours | $16.352 |
| Encrypted gp3 root EBS | $0.0912/GB-month | 30 GB | $2.736 |
| One auto-assigned public IPv4, used for outbound connectivity | $0.005/hour | 730 hours | $3.650 |
| S3 Standard, first storage tier | $0.025/GB-month | 6 GB average including archive versions | $0.150 |
| S3 PUT/COPY/POST/LIST | $0.005/1,000 requests | 1,000 | $0.005 |
| S3 GET/other requests | $0.0004/1,000 requests | 10,000 | $0.004 |
| Session Manager on EC2 | No additional service charge | Operator sessions | $0 |
| VPC, subnet, security group, IAM, internet gateway, CloudFormation control plane | No separately provisioned paid gateway/controller | One stack | $0 |
| **Estimated total** | | | **$22.897 ≈ $22.90/month** |

At **60 instance-hours/month**, retaining EBS and the same assumed S3 usage all month, the estimate is **$4.539 ≈ $4.54**. A stopped instance does not stop EBS/S3 billing. The template uses an auto-assigned address, not a retained Elastic IP; its address is released on stop and can change on restart. Session Manager uses the instance ID, so no stable public IP is needed.

The public subnet/address supplies outbound access; application access remains private through SSM, with **zero inbound security-group rules**. A private subnet without public IPv4 would require a different, separately priced egress/endpoint design for SSM, packages and artifact transfer. No NAT Gateway, load balancer, PrivateLink endpoints, Route 53, ECR, paid AI APIs, custom KMS key, paid log ingestion, backups service or EBS snapshots are included or silently assumed.

The 6 GB S3 assumption approximates thirty roughly 176 MiB compressed backups plus release images/source and modest version overhead. It is not measured cloud storage. Retained versions, more releases or larger corpora increase it. Current backups expire after 30 days and noncurrent versions after 7 days; artifact versions have no automatic expiration, so review them. Same-region EC2/S3 transfer is the intended path. Internet egress is not modeled as unlimited/free: keep demonstrations within the account's applicable free transfer allowance and reprice any expected excess before approval. Do not assume the whole account's allowance is unused.

T4g CPU credits are explicitly **standard**, avoiding surplus-credit charges but allowing throttling after credits are exhausted. Preparation is a CPU burst and may run more slowly than the local eight-CPU VM. Four GiB is an initial capacity assumption: the prior local preparation sample reached about 1.66 GiB plus Qdrant/OS overhead. Run ingestion with API/UI stopped. Thirty GB includes Ubuntu, Docker layers/cache, data and local staging; monitor free space and retain off-host backups. No availability or throughput guarantee is made.

AMD64 alternatives from the same regional price-list read: `t3a.medium` **$0.0246/hour** (730-hour compute $17.958), `t3.medium` **$0.0448/hour** ($32.704). Both have 2 vCPUs/4 GiB; application AMD64 execution was not tested. ARM64 was selected because the actual locked application and network Qdrant were exercised on Linux ARM64, with a lower quoted compute rate.

Sources: [AWS Mumbai EC2/EBS price list](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonEC2/current/ap-south-1/index.csv), [AWS Mumbai S3 price list](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonS3/current/ap-south-1/index.csv), [public IPv4 pricing](https://aws.amazon.com/vpc/pricing/), [Session Manager pricing](https://aws.amazon.com/systems-manager/pricing/), [EC2 On-Demand pricing and transfer terms](https://aws.amazon.com/ec2/pricing/on-demand/). Exact selected SKU/rate rows and retrieval timestamps are in the JTP-FS-4B evidence directory.
