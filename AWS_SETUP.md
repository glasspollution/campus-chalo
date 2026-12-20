# AWS local development

The founder authorises use of the existing local AWS profile **ai-tools** for Campus Chalo integration. Use it for project-scoped CLI calls, local SDK clients, integration checks and deployment tooling. Never fall back to default or another account. The configured region was us-east-1 and a read-only STS check succeeded during setup. Recheck at the beginning of a new session. This does not prove model access, credits or resource permissions.

## PowerShell session
```powershell
$env:AWS_PROFILE = 'ai-tools'
aws configure get region --profile ai-tools
aws sts get-caller-identity --profile ai-tools --query 'length(Account)' --output text --no-cli-pager
```

A successful length check prints 12 without displaying the account number. Confirm the intended account privately before changes. Keep the profile setting local to this process. If access expires report the specific authentication issue and continue local tests. Do not read out credentials, ask for pasted keys, copy AWS files into the project or embed the profile in browser code. Use the local SDK credential provider chain with the selected profile, and scoped execution roles in AWS.

## Integration order
1. Check the region and required service access. Keep infrastructure in a dedicated campus-chalo-dev stack with project tags. Preview changes, expected charges and cleanup. Avoid account-wide changes.
2. Wire the planner to Lambda, API Gateway and DynamoDB first. Exercise one synthetic delay and concurrent votes. Verify the transaction with a redacted trace.
3. Add EventBridge refreshes with rate limits and a disable switch. Add Bedrock only with model access and a tested fallback. Use Amplify hosting and Cognito user pools when needed. Campus identity verification is separate from the operator's AWS profile.
4. Capture real evidence, clean up temporary test data and document teardown. The founder reports $200 in AWS credits. Check eligibility and remaining balance before paid work. Keep alerts, bounded retries and automatic expiry. Do not assume external transport APIs are covered.
5. Keep permissions specific to this project. Avoid destructive, public or unrelated changes outside user authorisation. No cloud resources were created by this documentation task.
