# Campus Chalo API for the UI

Run `python -m backend.server --origin http://localhost:3000` from the project root. Replace the origin with the UI's exact origin. Base URL is `http://127.0.0.1:8000`. See [server setup](SERVER.md) for credentials and storage.

Use JSON, integer Unix **seconds** and integer minutes. Display times with Asia/Kolkata and multiply seconds by 1000 for JavaScript Date. Successful views contain `sourceMode` (replay or live) and `now`. Keep replay visibly labelled. Live mode can include manual arrivals. Read `run.source`, `run.status` and `run.observed` before presenting an ETA.

```js
async function campus(user, path, method = "GET", data, key = crypto.randomUUID()) {
  const headers = { Authorization: "Bearer replay-" + user };
  if (method !== "GET") {
    headers["Idempotency-Key"] = key;
    headers["Content-Type"] = "application/json";
  }
  const response = await fetch("http://127.0.0.1:8000" + path, {
    method, headers, body: data && JSON.stringify(data), cache: "no-store"
  });
  const result = await response.json();
  if (!response.ok) throw Object.assign(new Error(result.error), { status: response.status });
  return result;
}
```

Use one unique key per action. Reuse that key on a network retry. Reload the current view after a duplicate response or 409. A 422 indicates invalid input, 403 indicates missing permission and 503 indicates a temporary failure. Never retry votes automatically against a new version.

## Student journey

1. GET `/schedule` is public. Filter rows by service_date and stop_id. Show the warning and synced_at. The schedule makes no seat guarantee.
2. GET `/me/plan` returns onboarding for an empty account. Use replay-student1 or replay-student2. Verified campus identity and display alias come from server provisioning. Passenger requests cannot grant verification.
3. POST `/services/resolve` with `{"mode":"train","service":"DEMO-T1","date":"2026-12-20","stop":"PNBE_A"}`. Flight replay uses flight, DEMO-F1 and PAT_A. Date is the origin service date. Show the returned candidates and confirm one. The opaque candidate belongs to this caller and expires in ten minutes. If unavailable, offer manual entry.
4. POST `/trips` with the selected mode, stop and candidate token, or use the manual example. Replace eta with `"here":true` for an immediate manual arrival. A manual trip replaces automated tracking. Resolve and select a candidate again to resume.
5. Poll GET `/me/plan` every 15–30 seconds while visible and after mutations. Use history for change notices. Poll even if the plan version is unchanged, since the number of votes may change. Disable votes offline. POST `/trips/{id}/refresh` with {} to request a bounded refresh.
6. PATCH `/trips/{id}` with the current **plan** version and changed onboarding fields. Editing withdraws a pending proposal and resets bus choices. Leave an agreed group first. DELETE the same path with the version to end the trip and remove access.
7. POST `/trips/{id}/choice` with `{"version":2,"action":"skip","run_id":"B1"}` or choose. Only the current recommended bus is selectable. Use pause or resume without run_id for the cab pool. Decline and timeout pause matching. PATCH cab and large to enable matching if initially disabled.

```json
{
  "mode": "manual",
  "eta": 1797743100,
  "stop": "PNBE_A",
  "buffer": 10,
  "wait": 45,
  "cab": true,
  "large": false,
  "preferSize": 2,
  "places": {"COMMON": 12, "PAT_A": 30}
}
```

Buffer means minutes from arrival to the original pickup. Wait begins then, even if the app refreshes later. A large bag uses an extra place in the three-place vehicle. preferSize is an optional soft preference of 2 or 3. The places object maps individually approved alternatives to **additional** travel minutes supplied by the student. The original pickup always costs zero. Send {} to remove alternatives. Use the two stop IDs or the additional meetingPoints in the timetable. The replay has a fictional COMMON pickup. Live operators can configure a JSON map of point IDs to labels via CAMPUS_MEETING_POINTS_JSON or SAM MeetingPointsJson when initializing storage. Travel minutes are student estimates. No map routing, GPS tracking or fare estimates are implied.

## Plan and meeting card

A trip view includes id, version, state, reason, run, checked, ready, latest, bus, cutoff, margin, group, history and scheduleWarning. Possible states include bus, tight, uncertain, no_bus, waiting, paused, proposed, agreed, disrupted and expired. Display the later nextBus when present. Tight connections require an explicit choice. Uncertain arrivals require confirmation through a fresh lookup or manual entry. An agreed group can review a newly available bus without losing the agreement.

GET `/groups/{id}` returns the member's group view. Use **group.version** for all the following POST bodies. Paths use group.id.

| Suffix | Body example | Effect |
|---|---|---|
| /meeting | {"version":1,"stop":"COMMON"} | Choose from options. A change clears all votes. |
| /vote | {"version":2,"vote":"accept"} | Only unanimity reveals aliases. |
| /vote | {"version":2,"vote":"decline"} | Pause this student and replan for others. |
| /leave | {"version":2} | Withdraw and revoke the meeting card. |
| /report | {"version":2} | Leave, block future pairing with the other members and increment an aggregate report count. |

Each option includes the caller's transfer, landmark and meet time. Show expires and the caller's accepted flag before agreement. A group has no booking authority. No phone numbers are exchanged. A disrupted plan requires leaving and forming a fresh agreement.

## Rehearse with a fresh replay database

```js
const plan = user => campus(user, "/me/plan");
const advance = time => campus("coordinator", "/admin/replay/clock", "POST", {time});
const vote = (user, group, vote) => campus(user, "/groups/" + group.id + "/vote",
  "POST", {version: group.version, vote});
console.log((await plan("aarav")).bus.run_id); // B1
await advance("07:40");
const first = (await plan("aarav")).group;
await advance("07:41");
await vote("kabir", first, "decline");
const second = (await plan("meera")).group;
await advance("07:42");
await vote("aarav", second, "accept");
await advance("07:43");
await vote("meera", second, "accept");
console.log((await plan("aarav")).group); // agreed, booked false
```

The clock moves forward on the fixture day and never votes for users. Start a fresh database using --db with a new filename to repeat. See [coordinator operations](SCHEDULE.md) for preview, publish, sync and overrides. GET `/admin/demand` returns aggregate state counts and report count. The replay blocks external sheet sync.
GET /admin/integrations requires a verified coordinator. It returns configuration flags, worker time, last ranking source and schedule warning. Presence does not guarantee provider access.
