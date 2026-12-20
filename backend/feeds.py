"""Read-only transport and timetable adapters. All times are UTC Unix seconds."""
import csv
import io
import json
import os
import re
import sqlite3
from contextlib import closing
from datetime import datetime, date, timezone
from urllib.parse import quote, urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import URLError, HTTPError


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def _get(url, headers=None, data=None):
    try:
        with build_opener(NoRedirect).open(Request(url, headers=headers or {}, data=data), timeout=5) as response:
            raw = response.read(2_000_001)
            if len(raw) > 2_000_000:
                raise RuntimeError("Feed response too large")
            return json.loads(raw)
    except HTTPError as error:
        raise RuntimeError(f"Provider HTTP {error.code}") from None
    except (OSError, URLError, ValueError, TimeoutError):
        # Never expose URLs, credentials, provider text or response bodies.
        raise RuntimeError("Feed unavailable") from None


def _stamp(value):
    if not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return int(dt.timestamp()) if dt.tzinfo else None
    except (ValueError, OverflowError):
        return None


def _validate(mode, service, day, stop):
    if mode not in ("train", "flight") or stop != ("PNBE_A" if mode == "train" else "PAT_A"):
        raise ValueError("Unsupported mode or stop")
    pattern = r"[0-9]{5,6}" if mode == "train" else r"[A-Z0-9]{2,3}[0-9]{1,4}[A-Z]?"
    if not isinstance(service, str) or not re.fullmatch(pattern, service):
        raise ValueError("Invalid service")
    try:
        if date.fromisoformat(day).isoformat() != day:
            raise ValueError()
    except (TypeError, ValueError):
        raise ValueError("Invalid service date") from None


def _candidate(mode, service, day, stop, eta, observed, status, source):
    return dict(mode=mode, service=service, date=day, stop=stop, eta=eta,
                observed=observed, status=status, source=source)


def resolve(mode, service, date, stop):
    _validate(mode, service, date, stop)
    usage = os.environ.get("CAMPUS_PREVIEW_USAGE_DB")
    if usage:
        # Count failed provider calls too, independently of app transaction rollback.
        with closing(sqlite3.connect(usage)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS usage (day TEXT, mode TEXT, calls INTEGER, PRIMARY KEY(day, mode))")
            changed = db.execute("""INSERT INTO usage VALUES (date('now','+330 minutes'), ?, 1)
                ON CONFLICT(day,mode) DO UPDATE SET calls=calls+1 WHERE calls < 12""", (mode,))
            if not changed.rowcount:
                raise RuntimeError("Daily local provider limit reached.")
    try:
        return _resolve(mode, service, date, stop)
    except (AttributeError, TypeError, KeyError, OverflowError):
        raise RuntimeError("Unrecognised provider response") from None


def _resolve(mode, service, date, stop):
    if mode == "train":
        key = os.environ.get("RAILRADAR_API_KEY")
        if not key:
            raise RuntimeError("Rail provider is not configured")
        url = "https://api.railradar.in/v1/trains/" + quote(service, safe="") + "/live?" + urlencode({"date": date})
        payload = _get(url, {"Authorization": "Bearer " + key})
        data = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(data, dict) or str(data.get("trainNumber")) != service or data.get("startDate") != date:
            raise RuntimeError("Unrecognised rail response")
        observed = _stamp(data.get("lastUpdatedAt"))
        rows = []
        for halt in data.get("route", []):
            if halt.get("stationCode") != "PNBE" or halt.get("isHalt") is False:
                continue
            exceptions = data.get("exceptions") or []
            # Any exception requires manual review unless explicitly understood.
            if exceptions or str(data.get("status", "")).lower() in ("cancelled", "canceled", "diverted"):
                status = "diverted" if str(data.get("status", "")).lower() == "diverted" else "cancelled"
                eta = _stamp(halt.get("scheduledArrival"))
            elif _stamp(halt.get("actualArrival")) is not None:
                eta = _stamp(halt.get("actualArrival"))
                # RailRadar also uses actualArrival for its future predictions.
                confirmed = (observed is not None and eta <= observed and
                             halt.get("provenance") == "observed" and
                             halt.get("status") in ("arrived", "departed", "at-station"))
                status = "actual" if confirmed else "estimated"
            elif _stamp(halt.get("estimatedArrival")) is not None:
                eta, status = _stamp(halt.get("estimatedArrival")), "estimated"
            else:
                eta, status = _stamp(halt.get("scheduledArrival")), "scheduled"
            if eta is not None and observed is not None:
                row = _candidate(mode, service, date, stop, eta, observed, status, "railradar")
                row.update(scheduled=_stamp(halt.get("scheduledArrival")), serviceName=data.get("trainName"))
                rows.append(row)
        if not rows:
            raise RuntimeError("No dated Patna station arrival available")
        return rows
    key = os.environ.get("AVIATIONSTACK_API_KEY")
    if not key:
        raise RuntimeError("Flight provider is not configured")
    # Current flights endpoint. Match the exact origin date below without requesting historical access.
    url = "https://api.aviationstack.com/v1/flights?" + urlencode({"access_key": key, "flight_iata": service, "arr_iata": "PAT"})
    payload = _get(url)
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
        raise RuntimeError("Unrecognised flight response")
    rows = []
    for item in payload["data"]:
        flight = item.get("flight") or {}
        arrival = item.get("arrival") or {}
        if flight.get("iata") != service or item.get("flight_date") != date or arrival.get("iata") != "PAT":
            continue
        state = str(item.get("flight_status", "")).lower()
        eta = _stamp(arrival.get("actual"))
        status = "actual"
        if state in ("cancelled", "diverted"):
            status, eta = state, _stamp(arrival.get("scheduled"))
        elif eta is None:
            eta, status = _stamp(arrival.get("estimated")), "estimated"
            if eta is None:
                eta, status = _stamp(arrival.get("scheduled")), "scheduled"
        # Feed retrieval time is not a provider observation timestamp.
        observed = _stamp(item.get("live", {}).get("updated")) if isinstance(item.get("live"), dict) else None
        if eta is not None:
            row = _candidate(mode, service, date, stop, eta, observed, status, "aviationstack")
            row.update(scheduled=_stamp(arrival.get("scheduled")), terminal=arrival.get("terminal"),
                       origin=(item.get("departure") or {}).get("iata"),
                       reportedTime=arrival.get("scheduled"), timezone=arrival.get("timezone"),
                       needsConfirmation=observed is None or (status == "actual" and eta > observed)
                       or (arrival.get("timezone") == "Asia/Kolkata" and
                           str(arrival.get("scheduled")).endswith(("+00:00", "Z"))))
            rows.append(row)
    if not rows:
        raise RuntimeError("No matching Patna arrival in the current flight feed")
    return rows


def observe(candidate):
    if not isinstance(candidate, dict):
        raise ValueError("Invalid candidate")
    mode, service, day, stop = (candidate.get(k) for k in ("mode", "service", "date", "stop"))
    _validate(mode, service, day, stop)
    if candidate.get("source") not in ("railradar", "aviationstack"):
        raise ValueError("Only live provider candidates may be refreshed")
    rows = resolve(mode, service, day, stop)
    if len(rows) != 1:
        raise RuntimeError("Ambiguous service; select a dated run")
    if (rows[0]["observed"] or 0) < (candidate.get("observed") or 0):
        raise RuntimeError("Provider returned an older observation")
    return rows[0]


def sheet_csv():
    token = os.environ.get("SHEETS_ACCESS_TOKEN")
    sheet = os.environ.get("SHEETS_SPREADSHEET_ID")
    area = os.environ.get("SHEETS_RANGE")
    if sheet and area and os.getenv("SHEETS_REFRESH_TOKEN"):
        form = dict(client_id=os.getenv("SHEETS_CLIENT_ID"), client_secret=os.getenv("SHEETS_CLIENT_SECRET"),
                    refresh_token=os.getenv("SHEETS_REFRESH_TOKEN"), grant_type="refresh_token")
        if not all(form.values()):
            raise RuntimeError("Incomplete Sheets OAuth configuration")
        reply = _get("https://oauth2.googleapis.com/token", data=urlencode(form).encode("ascii"))
        token = reply.get("access_token") if isinstance(reply, dict) else None
        if not isinstance(token, str):
            raise RuntimeError("Sheets authorization unavailable")
    if not token or not sheet or not area:
        raise RuntimeError("Google Sheets is not configured")
    url = ("https://sheets.googleapis.com/v4/spreadsheets/" + quote(sheet, safe="") +
           "/values/" + quote(area, safe="") + "?valueRenderOption=FORMATTED_VALUE")
    payload = _get(url, {"Authorization": "Bearer " + token})
    if not isinstance(payload, dict) or not isinstance(payload.get("values"), list):
        raise RuntimeError("Unrecognised sheet response")
    out = io.StringIO(newline="")
    csv.writer(out).writerows(payload["values"])
    return out.getvalue()
