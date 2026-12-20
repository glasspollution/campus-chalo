# Campus Chalo product specification
Version 1.0 • Proposed pilot • RIT Patna, as described by the founder • Mobile-first web app

## 1. Product promise

A student arriving in Patna after winter break should be able to answer three questions on one screen. Can I catch the college bus? Where and when do I meet it? If I miss it, who can I share a cab with?

The student enters the journey once. A travel agent checks arrival updates and the student body's daily bus schedule. When fog changes the journey, the app explains what changed and proposes the next feasible option. Students retain control of their ride and whom they meet.

**Success for the pilot** means a student can get from arrival details to a credible next step without asking a coordinator to manually search a chat group. A credible outcome can be a bus recommendation, a mutually accepted cab group or an explicit explanation of why no option is available.

## 2. Why this belongs at this college

The founder reports an existing spreadsheet-fed bus app. It answers when a bus runs. A student on a delayed train still needs to work out which departure is reachable, whether another student is arriving nearby and how to coordinate a backup. The new product reads the existing timetable and combines it with individual arrival constraints. The student body keeps its familiar publishing process.

Winter fog is the main disruption story. The same system can support semester openings, festive returns and ordinary weekends. The pilot covers inbound trips to one campus. Outbound journeys, city-wide ride hailing and general travel planning are outside the first release.

## 3. People and authority

| Person | Can do | Cannot do |
|---|---|---|
| Student | Manage own trip, choose buffers, request matching, accept or decline, leave a group | Search all arrivals, see other travellers' tickets or change the timetable |
| Student transport representative | Preview and publish departures, correct or cancel a run, see aggregate unmet demand | View personal itineraries by default, force a cab group or guarantee seats from a timetable |
| Campus administrator | Configure campus, stops, trusted coordinator roles, verification and source mapping | Treat a spreadsheet edit as passenger consent |
| Travel agent | Retrieve evidence, propose a plan, explain changes and request confirmation | Fabricate timings, disclose identities, buy a ride or commit on a student's behalf |

For a real pilot, require verified campus membership for group participation. A guest may explore a public timetable. Use distinct, labelled simulation accounts in the demo.

## 4. The reference journey

At 07:30 IST Aarav is on a train due at Patna Junction at 08:10. He needs 15 minutes to reach the agreed pickup. The 08:45 bus closes boarding at 08:40. He has 15 minutes of margin. The screen shows the stop, departure, source time and the fact that seats are unverified.

At 07:40 the arrival estimate moves to 09:20. Aarav will be ready at 09:35. The next bus at 12:00 exceeds his 45-minute maximum wait. He has opted into shared cabs. Meera and Kabir at the same pickup can also leave at 09:45. The agent proposes a three-person group and asks each person separately. Kabir declines. Aarav and Meera receive a revised two-person proposal. Both accept. They see a common meeting point and a reminder that they still need to book their cab.

A flight landing at Patna airport around the same time never joins this group automatically. Similar clock times do not imply a shared pickup. See [replay data](fixtures/replay.json).

## 5. Student experience

### A. Add a journey

Use three tabs with a visible manual fallback. Default destination to the configured campus gate. Display all local times in IST with dates on overnight journeys.

| Mode | Required input | Confirmation before monitoring |
|---|---|---|
| Train | Train number, date of service at origin or enough information to resolve it, arrival station | Show service name, origin date, target stop and scheduled arrival. Ask the user to pick the run if ambiguous |
| Flight | Airline and flight number, departure date and arrival airport | Confirm route, flight date and arrival terminal if available. Resolve codeshares to one operating arrival |
| Manual | Date, local arrival time, named pickup point | Show editable time and label it student-provided. Offer an Already here action |

If a train spans multiple days, ask for the student's arrival date and show possible runs when they do not know the origin date. Never silently select today's train. Do not request PNR, ticket photos or payment details.

Collect minutes to reach the pickup, maximum acceptable wait, and whether to consider shared cabs. Suggest editable defaults of 15 minutes from a train, 35 from a flight and 0 for someone already at the pickup. These are assumptions, not measured transfer times. Ask about luggage if the user requests a cab. Allow one active inbound journey per student in the pilot.

### B. My return

The top card answers what to do next. Include a plain-language reason, a pickup landmark, date and time, evidence source, last checked time and an Edit arrival action. Distinguish estimated arrival, actual arrival, ready time and boarding cutoff. Avoid displaying a countdown when the source is stale.

| State | Example copy | Action |
|---|---|---|
| Checking | Looking up your train at Patna Junction | Enter time myself |
| Bus fits | Reach Gate A by 08:40 for the 08:45 bus. Seats unverified. | Use this plan |
| Tight connection | You have 3 minutes of margin. | See backup |
| Uncertain | Last train update was 24 minutes ago. Can you confirm your arrival? | Update time |
| No bus fits | Ready at 09:35. Next bus at noon exceeds your 45-minute wait. | Find classmates |
| Waiting | No compatible classmates yet. We will keep checking until 10:20. | Edit wait or stop |
| Proposed | Two of you can leave Gate A at 09:45. | Accept or decline |
| Agreed | Group agreed. Meet at Gate A at 09:45. Cab still needs booking. | View meeting card |
| Ended | Trip completed or cancelled. | Remove trip |

Display changes as a short comparison between old and new plans. Keep a reason history. Never rely on red or green alone. Announce status changes to screen readers. Support keyboard use, large touch targets, reduced motion and a low-bandwidth text view. Cache the last known plan with an offline timestamp and disable confirmations while offline.

### C. Monitor and replan

Recheck active trips on a bounded schedule, when a coordinator publishes a change, when a student edits their arrival or when a compatible student joins the pool. Reuse one status observation for students on the same service and stop. Notify in-app when the recommended action changes. A one-minute ETA fluctuation should not generate repeated alerts.

A manual override remains authoritative until the student resumes tracking. For a cancellation or diverted service, pause automatic matching and ask for a new arrival. If no data is available, explain that tracking is unavailable and allow manual planning. Do not treat missing schedule data as proof that a bus does not exist.

### D. Choose a campus bus

Only consider active departures serving the exact selected stop and campus within the student's wait window. Prefer the earliest comfortably reachable bus. Show tight options with a warning. If capacity is unknown, say so. A student choosing a bus is expressing intent. Never decrement capacity from a read-only schedule. Allow a traveller to report a full or missed bus for their own plan without cancelling it for others.

### E. Form a shared cab group

When no acceptable bus remains, explain why. If the student has opted in, search immediately. Otherwise ask first. Students may explicitly reject an impractical bus and request a cab. Match only verified members of the same campus with compatible pickup locations, destinations, time windows and luggage capacity.

Before acceptance show group size, proposed time, meeting landmark, response deadline and any cost assumptions. Keep names and phone numbers hidden. Avoid speculative fares. If users supply a total quote, show an equal split labelled as an estimate and recompute when membership changes.

Require unanimous consent to the exact same proposal version. A decline, expiry or material change invalidates that version. Recompute for the remaining pool and ask again. A declined student is paused until they opt back in. After agreement reveal chosen display names and a private meeting card. Contact exchange requires separate consent. Provide Leave and Report controls. Never match blocked peers.

A newly added bus can be offered to an agreed group. Do not dissolve an agreed ride silently. If a delay makes it impossible, warn all members, mark the plan disrupted and require a fresh agreement. Stop replanning when students mark the ride started.

## 6. Coordinator experience

1. Select a trusted sheet mapping or upload the sample CSV. Show the campus, service date, last successful sync and source.
2. Preview additions, changes, cancellations and invalid rows. Identify errors by row and column. Never publish a partially invalid replacement.
3. Provide a mobile form for a single departure with stop, date, local time, destination, boarding cutoff, service status and optional notes.
4. Preview how many plans are affected. Publish a versioned change. Recompute only related trips and show the result.
5. Allow a temporary cancellation or correction with a reason and expiry. Preserve the original row. Keep an audit trail of who changed what and when.
6. Show total students considering a bus, waiting for cabs and without options by time range. Clearly distinguish interest from actual boardings.

A daily refresh must not repeat yesterday's departures. Manual additions survive sheet refresh. Expired changes disappear after the service ends. Detect stale sheets, missing dates, duplicate IDs, changed headers and accidental empty imports. See [engineering guide](ENGINEERING.md).

## 7. Scope and trade-offs

**First release** includes all three arrival modes, provider adapters with visible availability, daily sheet import and coordinator edits, one campus, bus feasibility, dynamic cab grouping, unanimous consent, in-app updates, one functioning AWS workflow and a reproducible demo. An offline replay is sufficient for development. Live coverage must be verified separately for each provider.

**After the core works** add Hindi copy, opt-in push alerts, anonymised demand forecasts and an optional coordinator view of alternative departure times. If the college actually controls reservations, add the original multi-person seat exchange algorithm with explicit acceptance and atomic updates. Never enable this from timetable data alone.

**Excluded** are automatic taxi dispatch, payment processing, tracking students' continuous GPS, train ticket changes, emergency guarantees, unsupported scraping and unrestricted public ride matching.

## 8. Acceptance and impact

| ID | Test | Passing result |
|---|---|---|
| P01 | Enter a multi-day train or ambiguous flight | Correct dated service confirmed before monitoring |
| P02 | Set a manual arrival during provider outage | Usable plan appears with manual source |
| P03 | Run the reference delay | Bus changes to a cab proposal with the correct reason |
| P04 | Add airport arrival at identical time | No cross-stop match |
| P05 | Decline and then submit an old acceptance | Old version rejected. Only current members can agree |
| P06 | Publish a cancellation or extra bus | Affected uncommitted trips replan. Agreed travellers receive a choice |
| P07 | Import stale, empty or duplicate rows | Last valid schedule retained with warning |
| P08 | No group or bus available | Honest fallback and expiry. No fabricated match |
| P09 | Two groups try to claim one person | At most one active assignment survives |
| P10 | Unverified user or unrelated student opens a group link | No private data returned |
| P11 | Provider repeats or sends older data | No time regression or duplicate alert |
| P12 | Compare two days at midnight IST | Correct service date and overnight wait window |
| P13 | Consent complete | Meeting card visible to members only. No taxi booking claim |
| P14 | Student selects a full bus or a tight connection | Full bus excluded. Tight bus carries warning and backup action |

Measure time to first usable plan, share of feasible bus recommendations, mutually accepted groups, unassigned travellers, wait minutes, duplicate assignments and replan latency. Separate simulated proposals from real agreements and completed rides. A bus recommendation is never a completed trip. Compare the same scenarios with a static timetable and first-come pairing. Record sample size, assumptions and failures. Pilot goals are zero invalid assignments and a clear plan or fallback for every input. No measured benefit is claimed yet.
