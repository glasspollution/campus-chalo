"""Validated, revisioned campus timetable. Functions return JSON-serializable state."""
import csv
import io
from datetime import datetime, date, time, timedelta, timezone
from . import feeds

IST = timezone(timedelta(hours=5, minutes=30))
FIELDS = ("run_id", "service_date", "stop_id", "campus_id", "departure_ist", "cutoff_min", "status", "capacity_state", "landmark")


class ScheduleError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status, self.message = status, message


def parse(csv_text):
    if not isinstance(csv_text, str) or len(csv_text) > 500000:
        raise ScheduleError(422, "Invalid schedule CSV")
    try:
        reader = csv.DictReader(io.StringIO(csv_text.lstrip("\ufeff")))
        if not reader.fieldnames or not set(FIELDS).issubset(reader.fieldnames):
            raise ValueError("Missing schedule columns")
        rows, keys = [], set()
        for raw in reader:
            r = {k: (raw.get(k) or "").strip() for k in FIELDS}
            if not r["run_id"] or len(r["run_id"]) > 64 or not all(c.isalnum() or c in "_-" for c in r["run_id"]):
                raise ValueError("Invalid run ID")
            day = date.fromisoformat(r["service_date"])
            if day.isoformat() != r["service_date"]:
                raise ValueError("Invalid service date")
            clock = time.fromisoformat(r["departure_ist"])
            if len(r["departure_ist"]) != 5 or clock.tzinfo:
                raise ValueError("Use HH:MM local time")
            cutoff = int(r["cutoff_min"])
            if not 0 <= cutoff <= 120:
                raise ValueError("Invalid boarding cutoff")
            if r["stop_id"] not in ("PNBE_A", "PAT_A") or r["campus_id"] != "CAMPUS":
                raise ValueError("Unknown stop or campus")
            if r["status"] not in ("active", "cancelled") or r["capacity_state"] not in ("unknown", "available", "full"):
                raise ValueError("Invalid status or capacity")
            key = (r["run_id"], r["service_date"], r["stop_id"])
            if key in keys:
                raise ValueError("Duplicate run")
            keys.add(key)
            r["cutoff_min"] = cutoff
            r["departure"] = int(datetime.combine(day, clock, IST).timestamp())
            rows.append(r)
        if not rows:
            raise ValueError("Empty schedule")
        return rows
    except (ValueError, TypeError, csv.Error) as exc:
        raise ScheduleError(422, str(exc)) from None


def init(csv_text_or_None, now):
    rows = parse(csv_text_or_None) if csv_text_or_None else []
    return {"rows": rows, "base_rows": rows, "revision": 1 if csv_text_or_None else 0,
            "synced_at": now if csv_text_or_None else None, "warning": None if csv_text_or_None else "Schedule unavailable",
            "last_attempt": None, "overrides": [], "audit": []}


def view(schedule, now):
    warning = schedule.get("warning")
    if schedule.get("synced_at") is not None and now - schedule["synced_at"] > 86400:
        warning = warning or "Schedule last updated over 24 hours ago"
    public_rows = [{k: v for k, v in r.items() if k in FIELDS or k == "departure"} for r in schedule["rows"]]
    return {"rows": public_rows, "revision": schedule["revision"], "warning": warning,
            "synced_at": schedule.get("synced_at")}


def _csv(rows):
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=FIELDS, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def _publish(schedule, rows, now):
    old = schedule["rows"]
    return {**schedule, "rows": rows, "revision": schedule["revision"] + (rows != old),
            "synced_at": now, "warning": None}


def _key(row):
    return row["run_id"], row["service_date"], row["stop_id"]


def _audit(schedule, action, now):
    entry = {"action": action, "at": now, "revision": schedule["revision"]}
    return {**schedule, "audit": [*schedule.get("audit", []), entry][-100:]}


def _expiry(row):
    day = date.fromisoformat(row["service_date"]) + timedelta(days=1)
    return int(datetime.combine(day, time(), IST).timestamp())


def _merge(schedule, rows, now, allow_missing=False, action="import"):
    overrides = [r for r in schedule.get("overrides", []) if r.get("_expires", _expiry(r)) > now]
    merged = {_key(r): r for r in rows}
    merged.update({_key(r): r for r in overrides})
    missing = [r for r in schedule["rows"] if _expiry(r) > now and _key(r) not in merged]
    if missing and not allow_missing:
        raise ScheduleError(409, "Import omits upcoming runs. Review and explicitly approve removal.")
    updated = {**_publish(schedule, list(merged.values()), now), "base_rows": rows, "overrides": overrides}
    return _audit(updated, action, now)


def _manual(schedule, rows, changed, now, body):
    reason = body.get("reason", "Coordinator update")
    if not isinstance(reason, str) or not reason.strip() or len(reason) > 160:
        raise ScheduleError(422, "Provide a short reason")
    expires = body.get("expires_at", _expiry(changed))
    if type(expires) is not int or not now < expires <= _expiry(changed):
        raise ScheduleError(422, "Override expiry must be before the end of the service day")
    changed = {**changed, "_reason": reason.strip(), "_expires": expires}
    rows = [changed if _key(r) == _key(changed) else r for r in rows]
    overrides = {_key(r): r for r in schedule.get("overrides", [])}
    overrides[_key(changed)] = changed
    updated = _publish(schedule, rows, now)
    return _audit({**updated, "synced_at": schedule.get("synced_at"),
                   "warning": schedule.get("warning"), "overrides": list(overrides.values())}, "manual", now)


def _check_revision(schedule, body):
    if body.get("revision") != schedule["revision"]:
        raise ScheduleError(409, "Schedule changed. Reload the current revision.")


def admin(schedule, actor, method, path, body, now):
    role = actor.get("role") if isinstance(actor, dict) else actor
    if role not in ("coordinator", "admin"):
        raise ScheduleError(403, "Coordinator access required")
    if not isinstance(body, dict):
        raise ScheduleError(422, "Invalid request")
    if method == "POST" and path == "/admin/schedule/preview":
        rows = parse(body.get("csv"))
        keys = {_key(r) for r in rows}
        missing = [{"run_id": r["run_id"], "service_date": r["service_date"], "stop_id": r["stop_id"]}
                   for r in schedule["rows"] if _expiry(r) > now and _key(r) not in keys]
        return {"rows": rows, "revision": schedule["revision"], "warning": None,
                "preview": True, "missing": missing}
    _check_revision(schedule, body)
    if method == "POST" and path == "/admin/schedule/publish":
        rows = parse(body.get("csv"))
        return _merge(schedule, rows, now, body.get("allow_missing") is True, "publish")
    if method == "POST" and path == "/admin/schedule/sync":
        try:
            rows = parse(feeds.sheet_csv())
        except RuntimeError:
            raise ScheduleError(503, "Sheet unavailable. Previous schedule retained.") from None
        return _merge(schedule, rows, now, body.get("allow_missing") is True, "sync")
    if method == "POST" and path == "/admin/runs":
        raw = body.get("run")
        if not isinstance(raw, dict):
            raise ScheduleError(422, "Run required")
        rows = parse(_csv([*schedule["rows"], raw]))
        return _manual(schedule, rows, rows[-1], now, body)
    if method == "PATCH" and path.startswith("/admin/runs/"):
        run_id = path.rsplit("/", 1)[-1]
        day, stop = body.get("service_date"), body.get("stop_id")
        matching = [i for i, r in enumerate(schedule["rows"]) if r["run_id"] == run_id and r["service_date"] == day and r["stop_id"] == stop]
        if len(matching) != 1:
            raise ScheduleError(404, "Run not found; supply service_date and stop_id")
        changes = body.get("changes", {})
        if not isinstance(changes, dict) or set(changes) - set(FIELDS[3:]):
            raise ScheduleError(422, "Invalid run changes")
        rows = [dict(r) for r in schedule["rows"]]
        rows[matching[0]].update(changes)
        validated = parse(_csv(rows))
        return _manual(schedule, validated, validated[matching[0]], now, body)
    raise ScheduleError(404, "Unknown schedule action")


def expire(schedule, now):
    overrides = schedule.get("overrides", [])
    active = [r for r in overrides if r.get("_expires", _expiry(r)) > now]
    if len(active) != len(overrides):
        merged = {_key(r): r for r in schedule.get("base_rows", [])}
        merged.update({_key(r): r for r in active})
        rows = list(merged.values())
        schedule = _audit({**schedule, "rows": rows, "overrides": active,
                           "revision": schedule["revision"] + (rows != schedule["rows"])}, "override_expired", now)
    return schedule


def tick(schedule, now):
    schedule = expire(schedule, now)
    local = datetime.fromtimestamp(now, IST)
    today_cutoff = datetime.combine(local.date(), time(5), IST).timestamp()
    last = schedule.get("last_attempt")
    if local.timestamp() < today_cutoff or (last is not None and last >= today_cutoff):
        return schedule
    try:
        rows = parse(feeds.sheet_csv())
        return {**_merge(schedule, rows, now), "last_attempt": now}
    except (RuntimeError, ScheduleError):
        return _audit({**schedule, "last_attempt": now, "warning": "Sheet sync unavailable or requires review. Previous schedule retained."}, "sync_failed", now)
