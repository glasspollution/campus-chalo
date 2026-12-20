# Campus Chalo operator guide

## What still needs account access

Use the ai-tools profile in us-east-1 only. This is a member account. The AWS organization simulator explicitly denied CreateStack, CreateFunction, CreateTable, CreateBucket, CreateUserPool, CreateSecret, API Gateway POST and EventBridge PutRule. Read attempts also failed for CloudFormation, Lambda, DynamoDB, Secrets Manager and Parameter Store. Bedrock InvokeModel simulation allowed the action, but model availability returned NOT_AUTHORIZED and a real Nova Micro request returned AccessDeniedException. An IAM allow alone cannot resolve the organization denials.

Ask the organization administrator for the following project-specific permissions or equivalent approved deployment role under ai-tools.

- Permit CloudFormation validation, SAM transform, create/update, describe and stack events for campus-chalo-dev. Permit the project to manage its Lambda function and permissions, log group, API Gateway HTTP API, routes, integrations, JWT authorizer, stage, DynamoDB table, Cognito user pool and client, EventBridge rule and targets, and the generated Lambda IAM execution role including PassRole to Lambda. Allow the corresponding tagging and rollback operations. Keep unrelated workloads out of scope.
- Permit a private campus-chalo-dev-* staging bucket with bucket ownership checks, tags, public access block, and encrypted object reads and writes under lambda/. Permit project secret creation, tagging, rotation, description and reads for campus-chalo-dev/feeds. The runtime role needs read access only to that secret.
- Enable Amazon Nova Micro on-demand access in us-east-1 for the operator smoke check and Lambda execution role. Verify model eligibility with the account owner. A credit balance alone does not establish service access. Do not upgrade a plan, subscribe to a model or alter organization policies as part of this script.

## Operator sequence

Require Python 3.12+ with boto3 and a valid ai-tools session. No UI build is required.

```powershell
python -m backend.aws_check
python -m unittest discover -q
python -m backend.provision
.\.venv\Scripts\cfn-lint.exe -r us-east-1 -t .aws-sam/campus-chalo-dev/template.yaml
```

Install cfn-lint into a project virtual environment for local template checks. Packaging alone works with the standard library. The allowlisted ZIP, SHA256SUMS and SAM template appear in .aws-sam/campus-chalo-dev. The preflight makes read-only checks. A missing project resource on first setup is expected. An explicit denial needs administrator action. The preflight checks fixed names, while CloudFormation generates physical IDs, so use the stack resources and endpoint for post-deployment verification.

### One-time provider enrollment

Obtain a [RailRadar](https://railradar.in/docs/live-train-status) API key and an [Aviationstack](https://aviationstack.com/documentation) key on plans allowing the required endpoints, dates, frequency and HTTPS. Confirm provider terms and quota before enabling polling. For the timetable, use a dedicated Google account with read access only to the appropriate timetable sheet. Obtain offline OAuth consent for spreadsheets.readonly using a Google web OAuth client. Keep the client secret and refresh token private. CSV publication works independently.

Run each applicable enrollment command in a private interactive terminal. The first command creates the project secret, subsequent commands merge that provider's fields. Run sequentially. No credential goes in chat, command arguments, .env files or the deployment ZIP.

```powershell
python -m backend.provision --enroll rail
python -m backend.provision --enroll flight
python -m backend.provision --enroll sheet
```

The Sheet prompt order is spreadsheet ID, A1 range, OAuth client ID, client secret and refresh token. Lambda refreshes secret configuration every five minutes and obtains a new short-lived Sheets token on each sync. Re-enroll to rotate credentials. Never authorize a paid provider plan implicitly.

### Deployment and verification

The deployment command performs AWS writes. Review credit coverage and set account budget notifications before running it. The project uses a private S3 artifact bucket, one SAM stack, a pay-per-request DynamoDB table with deletion protection, an HTTP API, a Lambda with reserved concurrency 5, a seven-day log group, an admin-provisioned Cognito user pool, and an optional minute scheduler. Secrets Manager, requests, storage, logs, inference and transport calls can incur charges. Polling and concurrency limits do not cap the bill. Use a fresh pilot account with Lambda concurrency headroom. Keep live refresh off until sources and quota are approved.

```powershell
python -m backend.provision --deploy
```

The command validates before creating anything, uploads the code, creates or updates the stack, waits for completion and verifies GET /schedule returns live mode. CloudFormation can expose the public timetable URL once the stack exists. Enrollment is admin-only. The initial roster is empty. Read the UserPool and UserPoolClient stack outputs. Provision approved accounts in that pool using the campus enrollment process. Use a confidential operator process to supply CAMPUS_MEMBERS_JSON keyed by Cognito sub as described in [SERVER.md](SERVER.md). Configure CAMPUS_FRONTEND_ORIGIN and CAMPUS_MEETING_POINTS_JSON before initializing the live storage. Membership is never inferred from client-provided roles. Re-run deployment with the roster in the environment. Omitted roster and origin settings retain previous stack values during updates. Do not publish real student details.

After credential enrollment and Nova authorization, enable the live integrations in one run.

```powershell
python -m backend.provision --deploy --feeds --bedrock --refresh
```

Use the same flags on later updates. Full deployment checks secret presence and a synthetic inference before uploading. The deployment path fails closed on missing authorization. For an existing external JWT issuer, use the template parameters JwtIssuer and JwtAudience together through a reviewed stack change instead of this default Cognito workflow.

Verify GET /admin/integrations as a coordinator. Configured flags indicate only that settings are present. Check lastWorkerAt advances, POST /admin/schedule/sync with the current revision and inspect the imported dates. Resolve and refresh one approved dated service per provider and compare the target arrival with provider evidence. Check lastRanking after an eligible pool with multiple equal-coverage allocations. Confirm GET /me/plan rejects unauthenticated access. Use synthetic accounts for all acceptance tests.

### Pause and teardown

Disable the stack's EventBridge rule to stop periodic work, and remove API access or set Lambda reserved concurrency to zero to stop interactive requests. For a permanent shutdown review retention, active users and data export with the owner. After explicit deletion approval, disable table deletion protection, remove the stack and verify log groups, retained tables, staging objects, bucket, and the separately enrolled secret. The script never deletes infrastructure or changes billing plans. Check failed stack events before retrying a rollback. No deployment has been verified against AWS in this workspace.
