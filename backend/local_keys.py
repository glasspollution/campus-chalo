"""Windows-only per-user credential vault. Never package this module for Lambda."""
from pathlib import Path
import json
import os
from getpass import getpass
import sys

KEYS = ("RAILRADAR_API_KEY", "AVIATIONSTACK_API_KEY")


def path():
    return Path(os.environ["LOCALAPPDATA"]) / "CampusChalo" / "feeds.dpapi"


def read():
    import win32crypt
    location = path()
    if not location.exists():
        return {}
    description, raw = win32crypt.CryptUnprotectData(location.read_bytes(), None, None, None, 1)
    if description != "Campus Chalo transport":
        raise ValueError("Unexpected credential store.")
    return {k:v for k,v in json.loads(raw).items() if k in KEYS and isinstance(v, str) and v}


def load():
    if os.name == "nt" and path().exists():
        for name, value in read().items():
            os.environ.setdefault(name, value)


def save():
    import win32crypt
    if not sys.stdin.isatty():
        raise RuntimeError("Use an interactive Windows terminal.")
    values = read()
    for key in KEYS:
        value = getpass(key + " (hidden, blank keeps existing): ").strip()
        if value:
            values[key] = value
    if set(values) != set(KEYS):
        raise ValueError("Both transport credentials required.")
    raw = win32crypt.CryptProtectData(json.dumps(values).encode(), "Campus Chalo transport", None, None, None, 1)
    location = path()
    location.parent.mkdir(exist_ok=True, parents=True)
    tmp = location.with_suffix(".tmp")
    tmp.write_bytes(raw)
    tmp.replace(location)
    if read() != values:
        raise RuntimeError("Credential verification failed.")
    print("Verified encrypted credentials for both providers.")


if __name__ == "__main__":
    save()
