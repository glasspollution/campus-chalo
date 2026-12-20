"""Short-lived, voluntary meeting pins for a mutually agreed group."""

from math import isfinite

LOCATION_TTL = 300


def expire(group, now):
    if "locations" not in group:
        return
    group["locations"] = {
        member: pin for member, pin in group["locations"].items()
        if group["state"] == "agreed" and member in group["members"]
        and pin["at"] + LOCATION_TTL > now
    }


def update(group, trip, body, now):
    if group["state"] != "agreed" or trip["id"] not in group["members"]:
        raise ValueError("Location sharing requires an agreed cab group.")
    if type(body.get("version")) is not int or body["version"] != group["version"]:
        raise ValueError("Group changed. Reload before sharing.")
    if body.get("stopSharing") is True:
        group.get("locations", {}).pop(trip["id"], None)
        return
    lat, lng = body.get("lat"), body.get("lng")
    if any(type(value) not in (int, float) or not -limit <= value <= limit
           or not isfinite(value) for value, limit in ((lat, 90), (lng, 180))):
        raise ValueError("Supply valid latitude and longitude.")
    expire(group, now)
    group.setdefault("locations", {})[trip["id"]] = {
        "lat": round(lat, 4), "lng": round(lng, 4), "at": now,
    }


def view(group, trip, now, trips):
    if group["state"] != "agreed" or trip["id"] not in group["members"]:
        return []
    aliases = {peer["id"]: peer["alias"] for peer in trips if peer["id"] in group["members"]}
    return [
        dict(pin, alias=aliases[member], mine=member == trip["id"])
        for member, pin in group.get("locations", {}).items()
        if member in aliases and pin["at"] + LOCATION_TTL > now
    ]
