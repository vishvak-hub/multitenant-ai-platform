# AWS Deployment Runbook (not yet executed)

## Before deploying
- On RDS the master user is not a superuser. Remove FORCE ROW LEVEL SECURITY on
  users and records, or login and seeding fail. app_user stays restricted.
- Do not run the demo seed with real data.

## Steps
1. Billing alarm at 50 USD. Check the estimate in AWS Pricing Calculator first;
   EC2 plus Multi-AZ RDS may exceed it.
2. RDS PostgreSQL 16, Multi-AZ, private subnet, backups on.
3. Private S3 bucket. Uploads via presigned URLs (planned; the app now uses a volume).
4. IAM role for EC2: only s3:GetObject and s3:PutObject on that bucket, plus
   CloudWatch log writing.
5. EC2 with Docker. Open only 443 (and 22 from your IP). Put HTTPS in front of the API.
6. git clone, create .env with new secrets, point DATABASE_URL at RDS,
   remove the db service from Compose.
7. docker compose up -d --build
8. Send logs to CloudWatch. Alarm on failed health checks and high CPU.
9. Check GET /health.

## Rollback
git checkout the previous tag, rebuild, restore an RDS snapshot if the schema changed.

## Roadmap
- Phase 1: pilot with one tenant
- Phase 2: real connectors, S3, encrypted tokens
- Phase 3: more tenants, ticket priority model, monitoring
