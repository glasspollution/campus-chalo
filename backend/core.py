"""Single-campus state machine. The transport commits successful calls atomically."""
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from . import feeds, planner, ranker, schedule, locations

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
DEMO = json.loads((FIXTURES / "replay.json").read_text(encoding="utf-8-sig"))
IST = timezone(timedelta(hours=5, minutes=30))
STOPS = ("PNBE_A", "PAT_A")


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status, self.message = status, message


def require(ok, message="Invalid input", status=422):
    if not ok:
        raise ApiError(status, message)


def number(value, low, high):
    require(type(value) is int and low <= value <= high)
    return value


def clock(time):
    return int(datetime.fromisoformat(DEMO["date"] + "T" + time + "+05:30").timestamp())


def initial(replay):
    now = clock("07:30") if replay else 0
    csv = (FIXTURES / "schedule.csv").read_text(encoding="utf-8-sig") if replay else None
    places = ({"COMMON": "Demo Central Pickup"} if replay else
              json.loads(os.getenv("CAMPUS_MEETING_POINTS_JSON", "{}")))
    require(isinstance(places, dict) and len(places) <= 20 and all(
        name.isascii() and name.isidentifier() and len(name) <= 32 and name not in STOPS
        and isinstance(label, str) and 0 < len(label.strip()) <= 100
        for name, label in places.items()), "Invalid meeting point configuration.")
    state = dict(replay=replay, now=now, places=places, schedule=schedule.init(csv, now), trips={}, groups={},
                 candidates={}, serial=0, blocks=[], reports=[])
    if replay:
        for row in DEMO["students"]:
            owner = row["id"]
            actor = dict(id=owner, alias=owner.title(), verified=True)
            data = dict(row, eta=clock(row["eta"]), cab=True, large=False)
            if row["service"]:
                candidate = dict(mode=row["mode"], service=row["service"], date=DEMO["date"],
                                 stop=row["stop"], eta=data["eta"], observed=now,
                                 status="estimated", source="replay")
                data["candidate"] = cache(state, owner, candidate, now)
            state["trips"][owner] = onboard(state, actor, data, now)
        replan(state, now)
    return state


def cache(state, owner, candidate, now, extend=True):
    for key, item in state["candidates"].items():
        if item["owner"] == owner and item["run"] == candidate and item["until"] > now + 60:
            if extend:
                item.update(until=now + 600, reuseUntil=now + 60)
            return key
    key = uuid4().hex
    state["candidates"][key] = dict(owner=owner, run=candidate, until=now + 600,
                                    reuseUntil=now + 60 if extend else now)
    return key


def resolve(state, owner, data, now):
    args = [data.get(k) for k in ("mode", "service", "date", "stop")]
    require(all(isinstance(v, str) and 0 < len(v) <= 40 for v in args))
    mode, service, date, stop = args
    require(mode in ("train", "flight") and stop in STOPS)
    if state["replay"]:
        rows = [dict(mode=mode, service=service, date=date, stop=stop, observed=now,
                     eta=clock("09:20" if mode == "train" and now >= clock("07:40") else r["eta"]),
                     status="estimated", source="replay") for r in DEMO["students"]
                if (r["mode"], r["service"], DEMO["date"], r["stop"]) == tuple(args)]
    else:
        reusable = [item["run"] for item in state["candidates"].values()
                    if item.get("reuseUntil", 0) > now and
                    [item["run"][k] for k in ("mode", "service", "date", "stop")] == args]
        if reusable:
            rows = list({json.dumps(row, sort_keys=True): row for row in reusable}.values())
            return dict(candidates=[dict(row, candidate=cache(state, owner, row, now, extend=False))
                                    for row in rows[:10]])
        try:
            rows = feeds.resolve(*args)
        except ValueError:
            raise ApiError(422, "Check the dated service and stop.")
        except RuntimeError:
            raise ApiError(503, "Tracking unavailable. Retry or enter an arrival manually.")
    require(all(row["observed"] is None or row["observed"] <= now for row in rows),
            "Invalid observation time.", 503)
    return dict(candidates=[dict(row, candidate=cache(state, owner, row, now)) for row in rows[:10]])


def onboard(state, actor, data, now, old=None):
    base = old or {}
    mode = data.get("mode", base.get("mode", "manual"))
    stop = data.get("stop", base.get("stop"))
    require(mode in ("manual", "train", "flight") and stop in STOPS)
    if mode == "manual":
        eta = now if data.get("here") is True else data.get("eta", base.get("eta"))
        require("eta" in data or data.get("here") is True or base.get("mode") == "manual")
        run = dict(source="manual", observed=now, status="manual", eta=eta)
    elif "candidate" in data:
        key = data["candidate"]
        require(isinstance(key, str))
        item = state["candidates"].get(key)
        require(item and item["owner"] == actor["id"] and item["until"] > now,
                "Resolve and confirm a current service first.")
        run = item["run"].copy()
        require(run["mode"] == mode and run["stop"] == stop)
    else:
        require(mode == base.get("mode") and stop == base.get("stop") and "eta" not in data,
                "Select a dated service or use manual mode.")
        run = base["run"]
    eta = number(run["eta"], now - 86400, now + 90 * 86400)
    same = mode == base.get("mode") and stop == base.get("stop")
    default = {"manual": 0, "train": 15, "flight": 35}[mode]
    buffer = number(data.get("buffer", base["buffer"] if same else default), 0, 240)
    wait = number(data.get("wait", base.get("wait", 45)), 0, 720)
    cab = data.get("cab", base.get("cab", False))
    large = data.get("large", base.get("large", None if cab else False))
    require(type(cab) is bool and type(large) is bool, "Confirm cab opt-in and luggage size.")
    require(not cab or actor["verified"], "Campus verification required.", 403)
    places = data.get("places", base.get("places", {}) if same else {})
    require(isinstance(places, dict))
    for name, minutes in places.items():
        require(name in STOPS or name in state.get("places", {}))
        number(minutes, 0 if name == stop else 1, 240)
    require(places.get(stop, 0) == 0)
    preference = data.get("preferSize", base.get("preferSize"))
    if preference is not None:
        number(preference, 2, 3)
    return dict(id=base.get("id", uuid4().hex), alias=actor["alias"], verified=actor["verified"],
                mode=mode, stop=stop, run=run, eta=eta, buffer=buffer, wait=wait, cab=cab,
                large=large, places={**places, stop: 0}, preferSize=preference,
                requested=base.get("requested", now), skipped=[], chosen=None,
                version=base.get("version", 0) + 1, history=base.get("history", []),
                due=now + interval(eta, now), checked=now)


def interval(eta, now):
    return 300 if eta - now <= 5400 else min(eta - now - 21600, 86400) if eta - now > 23400 else 1800


def refresh(state, now):
    due = {}
    for t in state["trips"].values():
        run = t["run"]
        if now > t["eta"] + (t["buffer"] + t["wait"]) * 60:
            continue
        if t["mode"] == "manual" or run["status"] in ("actual", "cancelled", "diverted"):
            continue
        if state["replay"]:
            if run["service"] == "DEMO-T1" and now >= clock("07:40"):
                run.update(eta=clock("09:20"), observed=clock("07:40"))
                t.update(eta=run["eta"], checked=run["observed"])
            continue
        key = tuple(run[k] for k in ("mode", "service", "date", "stop"))
        due.setdefault(key, []).append(t)
    budget = 2
    for trips in sorted(due.values(), key=lambda group: min(t["due"] for t in group)):
        if not budget or min(t["due"] for t in trips) > now:
            break
        budget -= 1
        try:
            update = feeds.observe(max(trips, key=lambda t: t["run"]["observed"] or 0)["run"])
        except (RuntimeError, ValueError):
            update = None
        for t in trips:
            if update and ((t["run"]["observed"] or 0) < (update["observed"] or 0) <= now or
                           (update["observed"] is None and t["run"]["observed"] is None and
                            update["status"] in ("cancelled", "diverted"))):
                t.update(run=update.copy(), eta=update["eta"])
            t.update(checked=now, unavailable=update is None, due=now + interval(t["eta"], now))


def group_for(state, trip):
    return next((g for g in state["groups"].values() if trip["id"] in g["members"]), None)


def new_group(state, proposal, now, source):
    state["serial"] += 1
    return dict(proposal, id=uuid4().hex, version=state["serial"], votes=[], state="proposed",
                expires=min(now + 300, proposal["meet"]), selection=source)


def replan(state, now):
    timetable = schedule.view(state["schedule"], now)
    rows = timetable["rows"]
    trips = {t["id"]: t for t in state["trips"].values()}
    for t in trips.values():
        plan = planner.bus_plan(t, rows, now)
        run = t["run"]
        if plan["state"] != "expired":
            if run.get("needsConfirmation") or run["observed"] is None or run["status"] in ("cancelled", "diverted") or (
                run["status"] not in ("actual", "manual") and t["eta"] - now <= 5400
                and (now - run["observed"] > 900 or run["status"] == "scheduled")):
                plan.update(state="uncertain", bus=None, cutoff=None, margin=None,
                            reason="Confirm your arrival before matching.")
            elif not plan["bus"] and not any(
                row["stop_id"] == t["stop"] and row["service_date"] ==
                datetime.fromtimestamp(plan["ready"], IST).date().isoformat() for row in rows):
                plan.update(reason="Schedule unavailable for this pickup date.")
        if not plan["bus"] or plan["bus"]["run_id"] != t["chosen"]:
            t["chosen"] = None
        t.update(plan=plan, ready=plan["ready"], latest=plan["latest"], blocked=[])
    for a, b in state["blocks"]:
        if a in state["trips"] and b in state["trips"]:
            state["trips"][a]["blocked"].append(state["trips"][b]["id"])

    kept, pending, assigned = {}, [], set()
    for g in state["groups"].values():
        if not all(mid in trips for mid in g["members"]):
            continue
        changed = g.get("landmark") != landmark(state, g["stop"], g["meet"])
        if g["state"] in ("agreed", "disrupted"):
            if changed or any(t["plan"]["state"] in ("expired", "uncertain") or
                   t["eta"] + 60 * (t["buffer"] + t["places"][g["stop"]]) > g["meet"]
                   or g["meet"] > t["latest"] for t in (trips[mid] for mid in g["members"])):
                g.update(state="disrupted", votes=[])
            kept[g["id"]] = g
            assigned.update(g["members"])
        elif g["expires"] > now:
            if not changed:
                pending.append(g)
        else:
            for mid in g["members"]:
                trips[mid]["paused"] = True
    pool = [t for t in trips.values() if t["plan"]["state"] == "waiting" and t["verified"]
            and t["cab"] and not t.get("paused") and t["id"] not in assigned]
    if state["replay"] and now < clock("07:40"):
        # Only the original demo students wait for the scripted delay.
        held = {state["trips"][r["id"]]["id"] for r in DEMO["students"] if r["id"] in state["trips"]}
        pool = [t for t in pool if t["id"] not in held]
    alternatives = []
    best = planner.match(pool, now, pending, alternatives=alternatives)
    chosen, source = ranker.choose(state, trips, [best, *alternatives], now)
    for proposal in chosen:
        old = next((g for g in pending if set(g["members"]) == set(proposal["members"])
                    and dict(stop=g["stop"], meet=g["meet"]) in proposal["options"]), None)
        if old:
            old.update(options=proposal["options"])
            group = old
        else:
            group = new_group(state, proposal, now, source)
            group["landmark"] = landmark(state, group["stop"], group["meet"])
        kept[group["id"]] = group
    state["groups"] = kept
    for g in kept.values():
        locations.expire(g, now)
    for t in trips.values():
        p = t["plan"]
        g = group_for(state, t)
        if g:
            p.update(state=g["state"], reason={
                "proposed": "Review this meeting point and vote.",
                "agreed": "Everyone agreed. You still need to book a cab.",
                "disrupted": "The meeting is no longer confirmed. Leave and choose a new plan."
            }[g["state"]])
        elif p["state"] == "waiting" and (not t["cab"] or t.get("paused")):
            p["state"] = "paused" if t.get("paused") else "no_bus"
        signature = [p["state"], (p["bus"] or {}).get("run_id"), p["cutoff"],
                     g["version"] if g else None, t["chosen"]]
        if signature != t.get("signature"):
            t.update(signature=signature, version=t["version"] + 1)
            t["history"] = (t["history"] + [dict(at=now, state=p["state"], reason=p["reason"],
                                                   eta=t["eta"], run=signature[1])])[-8:]

def maintain(state, now):
    state["schedule"] = schedule.expire(state["schedule"], now)
    for key, item in list(state["candidates"].items()):
        if item["until"] <= now:
            del state["candidates"][key]
    for owner, t in list(state["trips"].items()):
        if now > t["eta"] + (t["buffer"] + t["wait"]) * 60 + 86400:
            del state["trips"][owner]
    state["reports"] = [r for r in state["reports"] if r["at"] + 86400 > now]
    replan(state, now)


def tick(state, now):
    if state["replay"]:
        now = state["now"]
    else:
        state["schedule"] = schedule.tick(state["schedule"], now)
    refresh(state, now)
    maintain(state, now)


def group_view(state, g, t, now):
    result = {k: g[k] for k in ("id", "version", "state", "stop", "meet", "options",
                                 "approximate", "selection")}
    result.update(size=len(g["members"]), accepted=t["id"] in g["votes"],
                  votes=len(g["votes"]), booked=False, transfer=t["places"][g["stop"]])
    result["landmark"] = g.get("landmark", g["stop"])
    result["options"] = [dict(option, transfer=t["places"][option["stop"]],
                              landmark=landmark(state, option["stop"], option["meet"]))
                         for option in g["options"]]
    if g["state"] == "proposed":
        result["expires"] = g["expires"]
    if g["state"] == "agreed":
        result["locations"] = locations.view(g, t, now, state["trips"].values())
        result["aliases"] = [peer["alias"] for peer in state["trips"].values()
                             if peer["id"] in g["members"]]
    return result


def landmark(state, stop, when):
    if stop in state.get("places", {}):
        return state["places"][stop]
    day = datetime.fromtimestamp(when, IST).date().isoformat()
    labels = {r["landmark"] for r in state["schedule"]["rows"]
              if r["stop_id"] == stop and r["service_date"] == day and r["landmark"]}
    return next(iter(labels)) if len(labels) == 1 else stop


def plan_view(state, t, now):
    if not t:
        return dict(state="onboarding", stops=list(STOPS), meetingPoints=state.get("places", {}))
    g = group_for(state, t)
    result = {k: t[k] for k in ("id", "mode", "stop", "eta", "buffer", "wait", "cab",
                                 "large", "places", "preferSize", "version", "history",
                                 "chosen", "run", "checked")}
    timetable = schedule.view(state["schedule"], now)
    result.update(t["plan"], group=group_view(state, g, t, now) if g else None,
                  trackingUnavailable=t.get("unavailable", False),
                  scheduleRevision=timetable["revision"], scheduleWarning=timetable["warning"],
                  syncedAt=timetable["synced_at"], seatsGuaranteed=False)
    return result


def check_version(item, body):
    require(type(body.get("version")) is int and item["version"] == body["version"],
            "Plan changed. Reload before responding.", 409)


def group_action(state, actor, t, path, method, body, now):
    require(actor["verified"], "Campus verification required.", 403)
    parts = path.strip("/").split("/")
    g = group_for(state, t)
    require(g and g["id"] == parts[1], "Group unavailable.", 409 if method == "POST" else 404)
    if len(parts) == 2 and method == "GET":
        return group_view(state, g, t, now)
    require(method == "POST" and len(parts) == 3, "Unknown action.", 404)
    check_version(g, body)
    action = parts[2]
    if action == "location":
        require(g["state"] == "agreed", "Agreement required.", 409)
        if state["replay"] and body.get("stopSharing") is not True:
            lat, lng = {"PNBE_A": (25.6022,85.1379), "PAT_A": (25.5924,85.0913),
                        "COMMON": (25.601,85.128)}[g["stop"]]
            dx, dy = [(0.0016,-0.0022),(-0.0012,0.0021),(0.002,0.002)][g["members"].index(t["id"])]
            body = dict(version=g["version"], lat=lat+dx, lng=lng+dy)
        try:
            locations.update(g, t, body, now)
        except ValueError as exc:
            raise ApiError(422, str(exc))
    elif action in ("leave", "report"):
        if action == "report":
            for owner, peer in state["trips"].items():
                if peer["id"] != t["id"] and peer["id"] in g["members"]:
                    pair = [actor["id"], owner]
                    if pair not in state["blocks"]:
                        state["blocks"].append(pair)
            state["reports"].append(dict(at=now, group=g["id"], size=len(g["members"])))
        t["paused"] = True
        del state["groups"][g["id"]]
    else:
        require(g["state"] == "proposed" and now < g["expires"], "Voting closed.", 409)
        if action == "meeting":
            option = next((o for o in g["options"] if o["stop"] == body.get("stop")), None)
            require(option, "Choose a feasible meeting point.")
            if option["stop"] != g["stop"]:
                state["serial"] += 1
                g.update(option, version=state["serial"], votes=[], expires=min(now + 300, option["meet"]))
                g["landmark"] = landmark(state, g["stop"], g["meet"])
        elif action == "vote":
            require(body.get("vote") in ("accept", "decline"))
            if body["vote"] == "decline":
                t["paused"] = True
                del state["groups"][g["id"]]
            elif t["id"] not in g["votes"]:
                g["votes"].append(t["id"])
                if set(g["votes"]) == set(g["members"]):
                    g["state"] = "agreed"
        else:
            raise ApiError(404, "Unknown action.")
    replan(state, now)
    return plan_view(state, t, now)


def dispatch(state, actor, method, path, data, now):
    owner = actor["id"]
    if state["replay"] and owner in ("student1","student2"):
        profiles = state.setdefault("profiles", {})
        if method == "POST" and path == "/me/profile":
            alias = data.get("alias")
            require(isinstance(alias, str) and 1 <= len(alias.strip()) <= 32 and alias.isprintable(),
                    "Choose a display name of up to 32 characters.")
            require(owner not in state["trips"], "End your current trip before renaming.", 409)
            profiles[owner] = alias.strip()
        actor = dict(actor, alias=profiles.get(owner, ""))
        if method == "POST" and path == "/me/profile":
            return dict(alias=actor["alias"])
    if method == "GET" and path == "/me/profile":
        require(owner, "Sign in first.", 401)
        return dict(alias=actor["alias"], role=actor["role"], verified=actor["verified"])
    if method == "GET" and path == "/schedule":
        return dict(schedule.view(state["schedule"], now), meetingPoints=state.get("places", {}))
    if path.startswith("/admin/"):
        require(actor["role"] == "coordinator" and actor["verified"], "Coordinator required.", 403)
        if method == "GET" and path == "/admin/integrations":
            def configured(*keys):
                return not state["replay"] and all(os.getenv(key) for key in keys)
            return dict(
                configured=dict(train=configured("RAILRADAR_API_KEY"),
                                flight=configured("AVIATIONSTACK_API_KEY"),
                                sheets=configured("SHEETS_SPREADSHEET_ID", "SHEETS_RANGE") and (
                                    configured("SHEETS_ACCESS_TOKEN") or
                                    configured("SHEETS_CLIENT_ID", "SHEETS_CLIENT_SECRET", "SHEETS_REFRESH_TOKEN")),
                                bedrock=configured("CAMPUS_BEDROCK_MODEL")),
                lastWorkerAt=state.get("workerAt"),
                lastRanking=state.get("ranking", {}).get("source"),
                scheduleWarning=schedule.view(state["schedule"], now)["warning"])
        if method == "POST" and path == "/admin/replay/clock" and state["replay"]:
            time = data.get("time")
            require(isinstance(time, str) and len(time) == 5)
            try:
                target = clock(time)
            except ValueError:
                raise ApiError(422, "Use HH:MM in IST.")
            require(target >= now, "Replay cannot move backwards.")
            state["now"] = target
            tick(state, target)
            return dict(time=time)
        if method == "GET" and path == "/admin/demand":
            counts = {}
            for trip in state["trips"].values():
                status = trip["plan"]["state"]
                counts[status] = counts.get(status, 0) + 1
            return dict(counts=counts, reports=len(state["reports"]))
        require(not (state["replay"] and path == "/admin/schedule/sync"),
                "Live sync disabled in replay.", 409)
        try:
            result = schedule.admin(state["schedule"], actor, method, path, data, now)
        except schedule.ScheduleError as error:
            raise ApiError(error.status, error.message)
        if result.get("preview"):
            before = state["schedule"]["rows"]
            result["affectedTrips"] = sum(
                planner.bus_plan(t, before, now) != planner.bus_plan(t, result["rows"], now)
                for t in state["trips"].values())
            return result
        state["schedule"] = result
        replan(state, now)
        return schedule.view(result, now)

    require(actor["role"] == "student", "Student required.", 403)
    t = state["trips"].get(owner)
    if t and not actor["verified"] and t["verified"]:
        t.update(verified=False, cab=False)
        g = group_for(state, t)
        if g:
            del state["groups"][g["id"]]
        replan(state, now)
    if (method, path) == ("GET", "/me/plan"):
        return plan_view(state, t, now)
    if (method, path) == ("POST", "/services/resolve"):
        return resolve(state, owner, data, now)
    if (method, path) == ("POST", "/trips"):
        require(not t, "Edit or end the existing trip first.", 409)
        state["trips"][owner] = onboard(state, actor, data, now)
    else:
        require(t, "Trip unavailable.", 404)
        if path.startswith("/groups/") and len(path.strip("/").split("/")) >= 2:
            return group_action(state, actor, t, path, method, data, now)
        base = "/trips/" + t["id"]
        require(path in (base, base + "/refresh", base + "/choice"), "Trip unavailable.", 404)
        g = group_for(state, t)
        if method == "POST" and path == base + "/refresh":
            if now - t["checked"] >= 60:
                t["due"] = now
                refresh(state, now)
        else:
            check_version(t, data)
            if method == "DELETE" and path == base:
                del state["trips"][owner]
                state["candidates"] = {k: v for k, v in state["candidates"].items() if v["owner"] != owner}
            else:
                require(not g or g["state"] == "proposed", "Leave the group before editing.", 409)
                if method == "PATCH" and path == base:
                    state["trips"][owner] = onboard(state, actor, data, now, t)
                elif method == "POST" and path == base + "/choice":
                    action = data.get("action")
                    if action in ("choose", "skip"):
                        bus = t["plan"]["bus"]
                        require(bus and data.get("run_id") == bus["run_id"], "Bus unavailable.", 409)
                        if action == "choose":
                            t["chosen"] = bus["run_id"]
                        else:
                            t["chosen"] = None
                            t["skipped"].append(bus["run_id"])
                    elif action == "resume":
                        require(t["cab"] and actor["verified"], "Opt in to cab matching first.")
                        t.update(paused=False, requested=now)
                    elif action == "pause":
                        t["paused"] = True
                    else:
                        raise ApiError(422, "Unknown choice.")
                else:
                    raise ApiError(404, "Unknown action.")
                if g:
                    del state["groups"][g["id"]]
    replan(state, now)
    return plan_view(state, state["trips"].get(owner), now)


def handle(state, actor, method, path, body, now):
    now = state["now"] if state["replay"] else now
    if method == "GET" and path == "/schedule":
        state["schedule"] = schedule.expire(state["schedule"], now)
    else:
        maintain(state, now)
    result = dispatch(state, actor, method, path, body, now)
    return dict(result, now=state["now"] if state["replay"] else now,
                sourceMode="replay" if state["replay"] else "live")
