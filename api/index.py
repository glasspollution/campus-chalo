"""Vercel replay. A signed, fictional snapshot travels with one browser tab."""
import hashlib
import hmac
import json
import os
from http.server import BaseHTTPRequestHandler

from backend.core import initial
from backend.server import Application
from backend.storage import encode


class Replay:
    def __init__(self, snapshot, key):
        self.key = key
        if snapshot is None:
            self.state = initial(True)
        else:
            signature, raw = snapshot.split(".", 1)
            if not hmac.compare_digest(signature, self.sign(raw)):
                raise ValueError("Unknown snapshot")
            self.state = json.loads(raw)

    def sign(self, raw):
        return hmac.new(self.key, b"replay-v1:" + raw.encode(), hashlib.sha256).hexdigest()

    def snapshot(self):
        raw = encode(self.state)
        return self.sign(raw) + "." + raw

    def transact(self, operation):
        return operation(self.state)


def invoke(payload, key):
    replay = Replay(payload.get("snapshot"), key)
    status, result = Application(replay, True).request(
        payload["method"], payload["path"], payload["headers"],
        encode(payload["data"]).encode() if "data" in payload else b"")
    return status, {"result": result, "snapshot": replay.snapshot() if status == 200 else None}


class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 2_000_000:
                raise ValueError
            payload = json.loads(self.rfile.read(size))
            key = os.environ["REPLAY_SIGNING_KEY"].strip().encode()
            if len(key) < 32:
                raise RuntimeError("Missing replay configuration")
            status, body = invoke(payload, key)
        except (ValueError, AttributeError, TypeError, KeyError, RecursionError):
            status, body = 400, {"result": {"error": "Invalid replay. Open a fresh tab to restart."}}
        raw = encode(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "private, no-store")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

