# Starting points: starter templates and example specs

SKILL.md step 2 picks the spec to copy; this file lists what there is to copy. Copy one
into the scratchpad, then change it (SKILL.md step 4).

## Starter templates

**Starter templates first.** `templates/` holds small specs that pass every rule
(`Layout OK`, no `rule:` line) as a document *and* as a slide, titled or not — from the
same file; `dx-vpn-tgw` also ships a slide-only `-slide` twin, which draws a cleaner slide than
the document spec does (each route table on its own column, larger text); each line you are meant to change is marked `# EDIT`, and the comments say
which keys keep it passing. When one is close to the request, copy it and change only
the `EDIT` lines first:

```bash
cp ${CLAUDE_SKILL_DIR}/templates/dx-vpn-tgw.layout.yaml /path/to/scratchpad/arch.layout.yaml
```

| Template (`templates/`) | What it draws | Pick it for |
|---|---|---|
| `multi-account-egress.layout.yaml` | AWS Cloud > Organization > accounts > a Region box in each: two workload accounts' App VPCs attached to a TGW shared from the Network account, egress through its Egress VPC (TGW ENI → NAT → IGW → Internet), 4 steps | multi-account, shared TGW (AWS RAM), centralized egress per account |
| `dx-vpn-tgw.layout.yaml` (document) + `dx-vpn-tgw-slide.layout.yaml` (slide) | on-premises → Direct Connect (transit VIF) → DX gateway, and CGW → Internet → Site-to-Site VPN (outside the Cloud, in the Direct Connect column) as the backup, into one TGW with two route tables (sub-captions say which attachments each is associated with and which propagate) and two VPCs with private subnets | hybrid DX + VPN, a TGW with several route tables |
| `cloudfront-vpc-origin.layout.yaml` | Users → CloudFront (VPC origin) → internal ALB in private subnets → an ECS service of one task per AZ; the IGW a VPC origin requires on the VPC border with no line, 3 steps | CloudFront in front of a private origin, ALB + ECS/Fargate |

## Example specs

When no template is close, copy the closest example spec.
`docs/examples/` holds finished, checked document-size layouts (`*.svg`, each with its
`*.png`), and `docs/examples/specs/` the spec that regenerates each one; for a slide,
`docs/examples/specs/slides/` holds the `mode: slide` specs of `docs/examples/slides/`
(each fits 1108 × 540 at 10pt). Pick the one whose topology is closest to the request
and **copy its spec into the scratchpad now**:

```bash
cp ${CLAUDE_SKILL_DIR}/docs/examples/specs/nfw-reference-architecture.layout.yaml /path/to/scratchpad/arch.layout.yaml
```

| Example (`docs/examples/`) | Spec (`specs/`) | What it draws | Pick it for |
|---|---|---|---|
| `nlb-reference-architecture.svg` | `nlb-reference-architecture.layout.yaml` | Users → IGW → one internet-facing NLB (TLS) → ASG of EC2 across 2 AZs, NAT gateway per AZ, Route 53 in the global strip, ACM · CloudWatch · S3 row, one-line note panel | one internet-facing load balancer in one VPC; the plainest VPC layout |
| `alb-reference-architecture.svg` | `alb-reference-architecture.layout.yaml` | 3-tier: ALB → ASG of EC2 → RDS primary/standby (Multi-AZ), AWS WAF, ACM, CloudWatch, S3 logs row, Route 53 | web app with a DB tier, WAF, regional services |
| `gwlb-reference-architecture.svg` | `gwlb-reference-architecture.layout.yaml` | distributed inspection: Application VPC (GWLBe per AZ, app subnets) beside a Security VPC (one GWLB, appliance ASG), steps 1–4 in a bottom panel | GWLB or appliances, ingress routing, a path that detours off the main line |
| `nfw-reference-architecture.svg` | `nfw-reference-architecture.layout.yaml` | centralized inspection: spoke VPCs A · B → TGW (Spoke RT, Firewall RT) → Inspection VPC (TGW ENI, firewall endpoint, NAT per AZ, IGW), routes as sub-captions, 5 steps | Network Firewall, centralized egress, any route-heavy TGW diagram |
| `centralized-egress.svg` | `centralized-egress.layout.yaml` | centralized egress: two identical App VPCs (App subnet EC2 → TGW ENI per AZ, no IGW) → TGW with Spoke RT beside the spoke attachments and Firewall RT beside the Security VPC attachment (appliance mode) → Security VPC (TGW ENI → firewall endpoint → NAT per AZ, one AWS Network Firewall, IGW) → Internet, 6 steps | centralized egress or inspection with the spoke VPCs drawn to the subnet, identical VPCs drawn identically, TGW route tables tied to the attachments they are associated with |
| `tgw-reference-architecture.svg` | `tgw-reference-architecture.layout.yaml` | on-premises CGW → Internet → Site-to-Site VPN → TGW A with four VPCs as single icons, TGW peering (the peering connection icon in the gap between the Regions) to TGW B, attachment types labeled once, a route-table node per TGW, one 4-step flow on the attachment lines | TGW hub and spoke, TGW peering, multi-Region, Site-to-Site VPN |
| `nlb-mtls-reference-architecture.svg` | `nlb-mtls-reference-architecture.layout.yaml` | client → IGW → NLB forking to one EC2 per AZ, security groups, ELB trust store fed from S3, ACM, subnet CIDRs, steps in a left legend pane | mTLS or trust stores, security groups, landscape figure, fork instead of a target-group box |
| `bedrock-dx-reference-architecture.svg` | `bedrock-dx-reference-architecture.layout.yaml` | on-premises Claude Code → Direct Connect (private VIF) → DX gateway → VGW → interface endpoints (bedrock-runtime, bedrock, sts) and Resolver inbound in a 2-AZ VPC, a second-Region VPC, Bedrock global cross-Region inference, 8 steps in a wide left pane | Direct Connect, hybrid DNS, interface endpoints / PrivateLink, private Bedrock access |
| `serverless-order-pipeline.svg` | `serverless-order-pipeline.layout.yaml` | a serverless event pipeline of 29 nodes (32 icons) folded into lanes: request lane (Users → CloudFront + WAF → API Gateway + Cognito → Lambda → DynamoDB → Streams → Pipes → event bus, CloudFront's default behavior to an S3 static web origin with OAC), the bus wrapping back left to a rule that feeds an analytics lane (SQS → Lambda → Firehose → S3) and a fulfillment lane (Step Functions → Lambda · SNS → Lambda → SES) above a 2-AZ VPC (Lambda per AZ → RDS Proxy with IAM auth → Aurora writer/readers, Secrets Manager endpoints), Cognito · CloudWatch · X-Ray · Secrets Manager on the top row, 9 steps in a bottom panel | serverless, event-driven or any pipeline of more than ~8 nodes in one row (fold it into lanes instead of one long row), VPC-attached Lambda, RDS Proxy |
| `../example.svg` | `example.layout.yaml` | the minimal skeleton: one VPC, 2 AZs, ALB, ASG of two EC2, IGW (slide spacing) | a topology none of the above resembles |

The examples are reference figures, not starters: most document examples pass R-fit in
a 1200px column as they are, but the wide ones do not (centralized-egress 9.4px,
bedrock-dx 9.5px, serverless-order-pipeline 10.8px) and need `text_scale` or a narrower
layout first (`text_fit.md`, "Document R-fit").

## Slide versions

`slides/` holds slide-size versions of the NLB, ALB, GWLB, NFW and TGW examples
(`slides/*.svg`, ≤ 1107 × 540, text ≥ 10pt on a titled slide), the deck made from them (`reference-architectures.pptx`) and a render of each
slide (`slides/*.png`). For a deck start from the `slides/` version: copy its spec from
`docs/examples/specs/slides/` (the `mode: slide` specs above), or take the draft path from
the `slides/` SVG.
The document-size reference layouts come out under 10pt on a titled slide; for
a slide start from their `docs/examples/slides/` versions instead.
