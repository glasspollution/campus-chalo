# Backend transport and storage

## Local replay

Run from the repository root with Python 3.12 or newer.

```powershell
python -m backend.server --origin http://localhost:3000
Invoke-RestMethod http://127.0.0.1:8000/schedule
Invoke-RestMethod http://127.0.0.1:8000/me/plan -Headers @{Authorization='Bearer replay-aarav'}
python -m unittest discover -s tests
python -m compileall -q backend tests
```

Replay persists in `campus-chalo-replay.sqlite3`. Use `--db` with a new path to start a separate run or `--port` to change the port. The server binds to loopback. Set `--origin` to the frontend's exact local origin for browser access. All replay users use synthetic bearer tokens. Available suffixes for `replay-` are `aarav`, `meera`, `kabir`, `isha`, `student1`, `student2`, `guest` and `coordinator`. The guest has student permissions without membership verification.

Every mutation takes an `Idempotency-Key`. Send one unique key per logical action and reuse it after an ambiguous transport failure. For 24 hours an exact retry returns `{"duplicate":true}` without private response data. Reload the relevant view after a duplicate. Reusing a key for a different action returns 409. Bodies are limited to 256 KiB and the loopback server allows 180 calls per minute per client IP. SQLite serializes state updates including votes and background ticks. The local worker ticks every 30 seconds.

## Local live integration

For an operator-only local test use `python -m backend.server --live`. The default live database is `campus-chalo-live.sqlite3`. Set `CAMPUS_MEMBERS_JSON` in the server process to a JSON object whose keys are provisioned subject IDs and whose values contain `role`, `alias` and a Boolean `verified`. Set `CAMPUS_LOCAL_TOKENS_JSON` to a JSON mapping from high-entropy random tokens of at least 32 characters to those subject IDs. Read the values from your local secret manager and send a provisioned token as the bearer credential. Replay credentials work only in replay mode.

For optional arrival and schedule feeds see [Transport and sheet feeds](FEEDS.md). Live manual entry works without a provider. Local AWS integrations use the `ai-tools` profile.

## AWS pilot template

[template.yaml](template.yaml) connects an HTTP API to Lambda, an isolated DynamoDB table and an optional EventBridge tick. `GET /schedule` is public and other application paths require a JWT from the configured issuer and audience. Member access uses the verified JWT subject and an operator-supplied subject mapping. Provision verified status and the coordinator role through the trusted campus enrollment process. The deployment mapping is configured through `MembersJson`. Use synthetic subjects and aliases for rehearsal. Keep the mapping to pilot size to fit the Lambda environment size limit.

Supply an optional `FeedSecretArn` with the JSON keys listed in [Transport and sheet feeds](FEEDS.md). Lambda reads it through Secrets Manager and refreshes the process cache every five minutes. Rotate short-lived sheet credentials independently. Use `BedrockModelArn` only for a model with verified direct invocation permission. `RefreshState` defaults to `DISABLED` and can enable a tick once per minute. `FrontendOrigin` controls the allowed browser origin. [SAM HTTP API reference](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/sam-resource-httpapi.html) and [SAM schedule reference](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/sam-property-function-schedule.html).

Use the [operator guide](OPERATIONS.md) to build the allowlisted ZIP, configure Cognito and provider credentials, deploy, and verify the live API. The initial stack creates an admin-only Cognito pool when no issuer is provided.

DynamoDB uses a strongly consistent snapshot read and a conditional versioned write, with up to four attempts. Confirmed assignments and their votes share the write. This is a small-pilot storage layout with a 375 KB snapshot ceiling and 1,000 outstanding mutation receipts. At higher volume split the snapshot into per-campus or per-day records and preserve atomic membership and consent writes. The template enables table deletion protection and seven-day function log retention.

The stack and external credentials were untested. SAM CLI was unavailable on the development host.

