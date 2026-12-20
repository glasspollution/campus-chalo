# Engineering and implementation guide

## Architecture
Suggested stack for one builder is Next.js with TypeScript, a shared pure planning library, an injectable clock, schema validation and unit tests. Use a responsive web app hosted on Amplify. Route authenticated requests through API Gateway to Lambda. Store versioned plans in DynamoDB. An EventBridge schedule triggers due refreshes. Use polling for in-app updates first. Use CloudWatch for redacted operational metrics. Keep local implementations behind the same interfaces.

The $200 credit balance is a reported ceiling, not a spending target. Check account region, permissions, quotas, model availability and credit eligibility before provisioning. Configure low budget alerts, cap calls, cache provider results, expire inactive jobs and document teardown. External data APIs may bill separately. No deployment is implied by this kit.

## Travel agent
Give the student a useful answer without requiring chat. A Bedrock tool-calling model can resolve ambiguous requests, select lookups and explain structured results. The scheduler and backend enforce the required refresh logic even if the model is offline. Use an approved model available to the account. Never send contact details or a passenger manifest to the model.

| Tool | Input | Result |
|---|---|---|
| resolve_service | mode, identifier, date, stop | dated candidate runs with confidence flags |
| get_arrival | confirmed run and stop | scheduled, estimated, actual, status, source, observation timestamp |
| read_schedule | campus, stop, date range | validated departures, revision and freshness |
| evaluate_options | authenticated trip ID and current version | eligible buses and reasons for exclusions |
| propose_group | authorised pool partition and revision | preview of compatible groups and meeting times |
| explain_plan | structured facts for this user | short reason, action and uncertainty |

A tool request is a suggestion. Resolve user identity and scope server-side. Schema-check arguments, treat sheet cells and provider text as untrusted data, reject unknown actions and never run instructions from imported text. Limit interactive loops to six calls and one retry per lookup. Use template copy on timeout. Validate every time and identifier in generated explanations against the plan. Only the authenticated backend may publish proposals or apply consent. Log tool names and elapsed time without raw prompts or secrets.

Suggested model instruction
> Help one student reach campus. Use only supplied evidence. Ask one clarification when a service is ambiguous. Explain the best reachable bus first and why a fallback is needed. Mention the last update and uncertainty. Never infer a reserved seat, booked taxi or agreement. Never identify a potential peer. Return a short summary and a next action from the supplied choices.

## Provider contracts
Implement ArrivalProvider.resolve and ArrivalProvider.observe for rail, flight, manual and replay. Live means a real provider response for the selected run. Keep synthetic IDs away from provider APIs. Include sourceMode in every response and badge the entire replay. Store UTC instants and show IST. Use the correct source timezone for flights and retain the origin service date for rail.

- [RailRadar documentation](https://railradar.in/docs/live-train-status) is a candidate third-party feed. Check key, terms, target stop ETA fields, run date and quota with a permitted test. A train's source date may precede the student's travel date. Never use final-destination ETA for an intermediate stop.
- [Aviationstack](https://aviationstack.com/documentation) is a candidate for scheduled, estimated and actual airport arrivals. Test coverage for PAT, codeshares, date filters and plan restrictions before relying on it.
- [Google Sheets values.get](https://developers.google.com/workspace/sheets/api/reference/rest/v4/spreadsheets.values/get) reads a configured range. Use read-only access to a dedicated timetable sheet shared by its owner. Keep credentials server-side. Support local CSV when permission is unavailable.
- [Bedrock client-side tool use](https://docs.aws.amazon.com/bedrock/latest/userguide/tool-use-client-side.html) and [DynamoDB transactions](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis.html) describe the model boundary and atomic updates.

Example refresh policy, adjustable to quota. Fetch on entry, every 30 minutes from six hours before arrival, and every five minutes in the final 90 minutes. Earlier trips show scheduled information. Cache by service, origin date and stop. Respect backoff and provider retry instructions. Record observedAt separately from fetchedAt. Ignore older observations. In the final 90 minutes, mark observations older than 15 minutes uncertain and request confirmation before new automatic group placement. Invalidate stale data on cancellation. Stop on actual arrival, user override, trip end or expiry as appropriate. A flight landing is not a curbside arrival. Preserve the transfer buffer.

## Schedule import
Use fixtures/schedule.csv as the canonical schema. Configure a header map for the actual sheet. A run_id identifies a single stop departure on a service date. Require a stable ID or a coordinator-supplied mapping for edits. Times are local 24-hour strings. Validate fixed stop IDs, campus, nonnegative cutoff, service date, status active/cancelled and capacity_state unknown/available/full. Reject invalid imports with row errors. A reported available seat is a snapshot, never a reservation.

Refresh at 05:00 IST daily and on coordinator request. Load both current and next dates when available. Use a content hash to skip duplicate updates. Stage a complete revision, preview differences, require review for missing runs or invalid data, then switch the active pointer atomically. Keep manual runs in a separate namespace. Expiring coordinator overrides take precedence over imported rows. Warn when last successful sync exceeds 24 hours. Never carry forward yesterday's schedule as today's. Missing dates should say Schedule unavailable.

## Planning rules
1. Determine arrival from active manual override, actual, fresh estimate or explicitly labelled schedule. Do not issue confident matches on stale estimates. Ready time is the later of now and arrival plus transfer buffer. Original latest acceptable departure is arrival plus buffer plus maxWait. Never extend it by refreshing.
2. Filter buses by campus, stop, active state and capacity. Require ready time at or before boarding cutoff and departure at or before latest acceptable departure. Sort comfortable options by departure. A margin under 10 minutes is tight and requires explicit choice. Respect a student's explicit decision to skip a service.
3. Pool only verified, opted-in and uncommitted travellers without an accepted bus option. Partition by campus and exact pickup. For the demo open cab proposals within 150 minutes of the earliest feasible meeting. Earlier trips wait. The replay starts 135 minutes before the meeting. To demonstrate a three-person proposal, hold the first pool batch for 10 simulated minutes from 07:30 to 07:40 and apply the ETA change before that batch. Production can use a shorter configurable batch.
4. Enumerate candidate groups of 2–3 for the pilot. Require overlapping windows, no blocked pairs and sufficient configured luggage capacity. Use one place per person and one extra place for a large bag in a three-place demo vehicle. Meeting time is the latest ready time rounded up to five minutes and must fit every latest departure. Never relax constraints silently.
5. For small pools select disjoint groups that maximise people matched, then minimise total wait, then preserve existing valid proposals, then break ties by request time and stable ID. Use bounded search for up to 12 people per partition. For larger pools use a deterministic earliest-deadline greedy fallback and label it approximate. Never move agreed members automatically.
6. A proposal expires at the earlier of five minutes or the meeting time. If already expired, do not issue it. A revision changes membership or time and clears prior votes. Reject expired or stale votes. A decline pauses that user. Recompute promptly for others. Commit unanimous acceptance with conditional version checks on the proposal and each member's active assignment. A failed condition triggers a reload. Never issue a taxi booking.
7. Idempotency key for an update combines trip, observation or schedule revision, and plan version. Show one alert per meaningful state change. If no candidate exists, leave a visible waiting state until the fixed deadline.

## Storage and API boundary
- Member stores campus, opaque ID, role, verification and display alias. Trip stores owner, service key, stop, buffer, maxWait, preferences, source, status and version.
- Observation stores service key, source time, fetched time, status and arrival fields. Departure stores canonical schedule row, source and revision.
- Plan stores trip, evidence IDs, reasons, choice and version. Proposal stores members, meeting, votes, revision, expiry and state. Assignment is unique per active trip. Audit stores non-sensitive action, actor ID and timestamp.
- POST /trips, PATCH /trips/{id}, GET /me/plan, POST /trips/{id}/refresh, POST /trips/{id}/choice and DELETE /trips/{id} are owner-scoped.
- POST /groups/{id}/vote accepts version and accept/decline. POST /groups/{id}/leave handles withdrawal. GET /groups/{id} returns a role-appropriate view.
- POST /admin/schedule/preview, POST /admin/schedule/publish and PATCH /admin/runs/{id} require coordinator role and expected revision. A replay clock endpoint exists only in isolated demo mode.
- Return 409 on stale versions, 422 for invalid inputs and a retryable unavailable state on provider failure. Require authenticated identity, authorisation on every object, request limits and idempotency keys on mutations.

Keep private fields out of sheet rows, public URLs and analytics. Remove access immediately on end or deletion. Default to purging identifiable trip and group records within 24 hours after closure via scheduled cleanup plus expiry safeguards. Expire abandoned trips after their last feasible window. Keep anonymous metrics separately. Never depend on delayed database expiry for access control.

## Delivery sequence for a 40-hour budget
| Hours | Deliverable and exit check |
|---|---|
| 0–3 | Verify sheet format if available, provider access, AWS access and time left. Lock fixture contracts |
| 3–10 | Implement planner, replay clock and tests for bus, grouping, deadlines and consent |
| 10–17 | Mobile intake, plan card, two simulated students and coordinator import |
| 17–24 | AWS API, persistent assignments, auth and concurrent vote tests |
| 24–30 | Provider adapters, refresh job, spreadsheet sync and agent tools. Show unsupported modes honestly |
| 30–34 | Exercise acceptance matrix, capture metrics, polish loading and failure states |
| 34–40 | Record real flows, edit film, document setup and verify submission links |

If time contracts, keep manual and replay paths, functional AWS execution and consent. Cut optional animation, forecasts and reservations first. Explicitly list unavailable live integrations as unfinished. Test with a frozen clock, provider mocks, duplicate events, simultaneous votes, sheet rollovers and two independent browser sessions. Compare fixture outcomes with PRODUCT_SPEC.md before recording.
