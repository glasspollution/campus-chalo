# Decision log

## Founder brief
- Original idea and folder name Ghar Wapsi. Founder requested a better public name.
- Pilot described by the founder as RIT Patna. Students return to campus after winter break via Patna. Preserve that spelling until the full institution name is confirmed.
- The existing college app displays a spreadsheet-backed bus timetable refreshed daily. A student representative can enter a bus trip. Work alongside that process.
- Accept a train number, flight number or manual arrival. An AI agent tracks changes, tries the college bus first and dynamically groups students for cabs if needed.
- Solo builder, about 40 hours estimated, $200 AWS credits reported, Claude Pro and ChatGPT Plus. Tool subscriptions do not establish API credentials.
- Animated pitch with real product footage. Carry forward the original ideas of visual replanning, consent, AWS evidence and measured results.

## Proposed defaults, changeable after validation
- Campus Chalo is the working name. Alternatives are Campus Saathi for a companion tone and BackToGate for English-first branding.
- One destination, configurable pickup points, no official college affiliation claimed. The demo uses fictional departures and student aliases.
- Recommend a timetable match without a seat guarantee. Only facilitate introductions for cabs. No dispatch or payment.
- Timings, walking buffers, group size, freshness thresholds and expiry periods below are pilot parameters, not campus policies.

## Questions for the first campus pilot
| Ask | Why it changes the product | Until answered |
|---|---|---|
| What is the official campus and gate, and which pickup stops do buses actually serve? | Prevents false matches across Patna | Use fixture locations only |
| Can we see a redacted sheet header and one example row? Who controls edits? | Determines column mapping and permissions | Import sample CSV |
| Does the bus accept walk-ins, reservations or both? Is there a boarding cutoff? | Determines whether availability can be promised | Schedule only |
| Will students use institutional email or another verification method? | Protects group membership | Simulation accounts only |
| Which train and flight provider accounts have quota for the pilot? | Determines freshness and cost | Manual entry and replay |
| Would students share a cab, how long would they wait and what contact method is acceptable? | Determines group formation and consent | Explicit opt-in, in-app meeting card |

## Validation before claiming impact
Ask a coordinator to reconstruct a recent delay with anonymised timings. Ask three students to enter a trip, identify the bus stop, interpret a missed bus, and decline a proposed cab without coaching. Record confusion, time to decision and whether they understood the difference between coordination and booking. Never present these planned interviews as completed research.

## Backend implementation

- Python standard library HTTP and SQLite support the independent UI with no local dependency install. The AWS pilot uses the same state machine in Lambda with an optimistic DynamoDB snapshot. The snapshot size, serialized local writes and in-transaction network calls constrain scale. See [server setup](backend/SERVER.md).
- The founder requested different-origin meetings. Each student approves specific alternatives and supplies transfer minutes. Rank feasible common points by worst transfer, total travel, then meeting time. Keep original pickups separate otherwise. Changing the selected point, landmark, time or membership invalidates votes. The demo central pickup and all fixture estimates are synthetic.
- Match verified opted-in students after bus checks. Rank up to four alternatives to the deterministic allocation for small pools. Optional Bedrock receives numeric costs only and can return an allocation index. Replay, unavailable inference, invalid model output and single-allocation decisions use rules. Configure CAMPUS_BEDROCK_MODEL with a permitted direct model and install boto3 locally for optional inference. Limit calls to one per minute per persisted pilot snapshot in ordinary operation. Concurrent retries may duplicate external calls. No ride purchase, GPS tracking or external messaging.
- Only one active trip per account. End it with DELETE. A report blocks all other members of the current group for the reporter. Block pairs persist across trips. Active trip records are purged by maintenance within a day after the waiting window ends. A persistent identity mapping is operator-managed. This is a pilot without campus self-registration, live routing or a moderation inbox.

### Checks on 2026-12-20

- `python -m unittest discover -q` passed 36 tests. `python -m compileall -q backend tests` passed. The first cross-stop test included a third eligible fixture traveller. Pausing that account isolated the two-person case. Real loopback HTTP tests cover student and coordinator requests, delay, changed proposals, concurrent votes, access revocation and alternate meeting locations. A host-side replay launch verified /schedule, /me/plan and /admin/demand after the sandboxed listener proved unreachable across processes.
- AWS CLI ai-tools STS and Bedrock catalog read checks succeeded outside the network sandbox. CloudFormation ValidateTemplate was explicitly denied by an organization policy. SAM CLI was unavailable. YAML parsing and mocked Lambda and DynamoDB conflict tests passed. No deployment, paid inference, credit verification, live transport, campus identity, Sheets access or field testing was performed. No Git repository was present at project start.


### AWS and provider follow-up, 2026-12-20

- The owner authorized autonomous project setup and confirmed that no transport provider accounts exist yet. Added optional admin-only Cognito, provider secret enrollment with hidden inputs, automatic OAuth token renewal, a coordinator configuration view, and an allowlisted deployment package. See [operations](backend/OPERATIONS.md).
- ai-tools STS succeeded. Free Tier reported an active free plan and USD 200 remaining. Billing credit applicability was denied. The organization membership check showed a member account. Policy simulation confirmed explicit organization denials for the infrastructure create actions. Bedrock InvokeModel simulated allowed but model availability reported NOT_AUTHORIZED and direct Nova Micro calls failed with AccessDeniedException. No infrastructure, subscriptions, IAM or billing changes were made.
- Verified python -m backend.provision (offline build), cfn-lint on the staged template (exit 0), python -m compileall -q backend tests and python -m unittest discover -q (41 passing). Restarted the local host and verified the coordinator integration view and student bus plan. Deployment, Cognito sign-in, live feeds, Google OAuth, and successful model inference remain unverified. The package build and mock deployment tests do not establish AWS execution.


### Mobile app, live lookup and design review

- Added the same-origin web app, fictional replay profile creation, signup and trip forms, matching radar, bus choice, coordinator upload, and an interactive Patna pickup map. Location sharing is a voluntary single pin rounded to four decimal places for up to five minutes after agreement. Replay pins use synthetic coordinates and the replay clock. Stop, leave, disruption or expiry revokes visibility. The line is a direct overview. External directions target the arrival area. Campus gates and routes still need confirmation.
- Added Windows DPAPI storage outside the repository. Verified RailRadar and Aviationstack over HTTPS through live onboarding and headless Chrome. A predicted future train time appeared in actualArrival. Treat it as estimated. The flight plan rejected its historical filter, so the client checks the exact service date on current arrivals. Missing telemetry or an ambiguous airport offset requires manual confirmation. Never infer a verified location or membership from a local guest session.
- Refined typography and map visuals. The optional comparison page uses six existing Storyset previews with links and credits. No replacement art was generated after the owner requested sourced options. The welcome art remains unchanged pending selection.
- The initial map overlay obscured street tiles. A second issue scaled rail strokes incorrectly. Both were corrected and checked in mobile and desktop Chrome. The local illustration comparison loaded all six previews. The Chrome journey used a separate temporary database and exercised signup, bus selection, CSV preview and publish, fog delay, decline, agreement and demo location sharing. Real location permission and live field performance remain untested. Final unit suite passed 47 tests, compileall, offline AWS packaging and cfn-lint passed. AWS deployment and model access remain blocked as recorded above.


## Interactive laptop preview and onboarding

- Integrated the selected Storyset artwork in journey order (E train, D bus, C carpool). Local violet and lavender SVGs retain linked attribution. The schedule is accessible from the introduction.
- Wide screens run the same app inside a scaled phone frame. The status bar follows replay time. Narrow screens use the app directly. Fixed clipped intake artwork by constraining the illustration grid.
- Verified with python -m unittest discover -q (47 passed), python -m compileall -q backend tests, node --check on device.js, journey.js and app.js, and node .ui-tools/phone.cjs (local Chrome harness with an isolated replay database). Exercised student onboarding, radar, bus choice, coordinator CSV publication, cab decisions and simulated location sharing. Checked laptop and phone viewport sizes. Physical phones and real GPS remain untested.

## Demo film

- The 2:58 AWS edit adds a 13-second architecture explanation at 01:41. Service names and responsibilities come from backend/template.yaml, backend/provision.py and backend/ranker.py. Label this as proposed deployment because organization restrictions prevented cloud execution.

- The Winter Hacks edit centers the opening and replan on fog and a missed bus. Show the optional Amazon Bedrock choice between eligible allocations with equal rider coverage as an explanation. Replay uses deterministic rules. Preserve explicit student consent after every rematch.

- Used layered Canvas 2D animation and captured app stills with programmed movement. Local Kokoro speech and an original procedural score accompany the fictional replay. No AWS execution or live AI inference appears in the film.
- The first capture left a fourth local rider eligible. Ended the temporary signup trip in the isolated test database before switching to the seeded accounts. Rechecked the three-to-two rider proposal, two votes and map. Corrected the map crop and ending delay overlay.
- [Build commands](film/README.md) cover capture, narration, score, rendering and assembly. All 47 unit tests passed. FFprobe showed 4,950 frames and audio and video durations of 165 seconds each. FFmpeg decoded the file without errors. The film remains local and unpublished.
