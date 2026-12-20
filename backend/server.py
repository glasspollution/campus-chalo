"""Standard-library HTTP server and AWS Lambda handler for Campus Chalo."""

import argparse
import base64
import binascii
from collections import defaultdict
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import mimetypes
from pathlib import Path
import os
import re
import secrets
import threading
import time
from urllib.parse import parse_qsl, urlsplit

from .core import ApiError, handle, initial, tick
from .storage import DynamoStore, SQLiteStore, StoreUnavailable, encode

MAX_BODY = 256 * 1024
MUTATIONS = {"POST", "PATCH", "PUT", "DELETE"}
METHODS = MUTATIONS | {"GET"}
REPLAY_IDS = ("aarav", "meera", "kabir", "isha", "coordinator", "student1", "student2", "guest")
FEED_ENV = ("RAILRADAR_API_KEY", "AVIATIONSTACK_API_KEY", "SHEETS_ACCESS_TOKEN",
            "SHEETS_REFRESH_TOKEN", "SHEETS_CLIENT_ID", "SHEETS_CLIENT_SECRET",
            "SHEETS_SPREADSHEET_ID", "SHEETS_RANGE")


def replay_actor(token):
    for name in REPLAY_IDS:
        if token == f"Bearer replay-{name}":
            return {
                "id": name,
                "alias": name.title(),
                "role": "coordinator" if name == "coordinator" else "student",
                "verified": name != "guest",
            }
    return None


def live_actor(subject):
    if not subject:
        return None
    profile = member_profiles().get(subject)
    if not isinstance(profile, dict) or profile.get("role") not in {"student", "coordinator"}:
        return None
    verified = profile.get("verified") is True
    role = profile["role"] if verified else "student"
    return {"id": subject, "alias": str(profile.get("alias", "Student"))[:40],
            "role": role, "verified": verified}


def member_profiles():
    profiles = json.loads(os.environ.get("CAMPUS_MEMBERS_JSON", "{}"))
    if not isinstance(profiles, dict):
        raise ValueError("Member configuration must be a JSON object")
    return profiles


def remove_revoked_members(state):
    profiles = member_profiles()
    active_students = {
        subject for subject, profile in profiles.items()
        if isinstance(profile, dict) and profile.get("role") == "student" and profile.get("verified") is True
    }
    revoked = set()
    for subject, trip in state.get("trips", {}).items():
        if subject not in active_students and trip["verified"]:
            trip.update(verified=False, cab=False)
            revoked.add(trip["id"])
    if revoked:
        state["groups"] = {
            group_id: group for group_id, group in state["groups"].items()
            if revoked.isdisjoint(group["members"])
        }


def bad_constant(_):
    raise ValueError("Non-finite JSON number")


def local_actor(token):
    if not token.startswith("Bearer "):
        return None
    candidate = token.removeprefix("Bearer ").encode()
    for provisioned, subject in json.loads(os.environ.get("CAMPUS_LOCAL_TOKENS_JSON", "{}")).items():
        if len(provisioned) >= 32 and hmac.compare_digest(candidate, provisioned.encode()):
            return live_actor(subject)
    return None


def clean_receipts(state, now):
    receipts = state.setdefault("_receipts", {})
    for key, record in list(receipts.items()):
        if record["expires"] <= now:
            del receipts[key]
    return receipts


class Application:
    def __init__(self, store, replay, clock=time.time, local_auth=False):
        self.store = store
        self.replay = replay
        self.clock = clock
        self.local_auth = local_auth

    def request(self, method, target, headers, raw_body=b"", actor=None):
        headers = {key.lower(): value for key, value in headers.items()}
        try:
            target_parts = urlsplit(target)
            path = target_parts.path
            if method not in METHODS:
                return 405, {"error": "Method not allowed"}
            if len(raw_body) > MAX_BODY:
                return 413, {"error": "Request body too large"}
            if self.replay and actor is None:
                actor = replay_actor(headers.get("authorization", ""))
            elif self.local_auth and actor is None:
                actor = local_actor(headers.get("authorization", ""))
            if actor is None:
                if (method, path) != ("GET", "/schedule"):
                    return 401, {"error": "Authentication required"}
                actor = {"id": "", "role": "anonymous", "verified": False, "alias": ""}
            data = dict(parse_qsl(target_parts.query, keep_blank_values=True, max_num_fields=25))
            if raw_body:
                data = json.loads(raw_body.decode("utf-8"), parse_constant=bad_constant)
                if not isinstance(data, dict):
                    return 422, {"error": "JSON object required"}
            now = int(self.clock())

            def dispatch(state):
                if not self.replay:
                    remove_revoked_members(state)
                return handle(state, actor, method, path, data, now)

            if method not in MUTATIONS:
                value = self.store.transact(dispatch)
                return 200, value
            key = headers.get("idempotency-key", "")
            if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,96}", key):
                return 400, {"error": "Valid Idempotency-Key required"}
            receipt_key = hashlib.sha256(encode([actor["id"], key]).encode()).hexdigest()
            canonical = json.dumps([method, path, data], sort_keys=True, allow_nan=False)
            signature = hashlib.sha256(canonical.encode()).hexdigest()

            def mutate(state):
                receipts = clean_receipts(state, now)
                previous = receipts.get(receipt_key)
                if previous is not None:
                    if previous["signature"] != signature:
                        return 409, {"error": "Idempotency key already used for a different request"}
                    return 200, {"duplicate": True}
                if len(receipts) >= 1000:
                    return 429, {"error": "Mutation limit reached. Retry later."}
                value = dispatch(state)
                state.setdefault("_receipts", {})[receipt_key] = {
                    "signature": signature, "expires": now + 86_400,
                }
                return 200, value

            return self.store.transact(mutate)
        except ApiError as error:
            return error.status, {"error": error.message}
        except StoreUnavailable:
            return 503, {"error": "Storage unavailable. Retry later."}
        except (UnicodeError, ValueError, RecursionError):
            return 400, {"error": "Malformed request"}

    def refresh(self):
        now = int(self.clock())

        def operation(state):
            if not self.replay:
                remove_revoked_members(state)
            tick(state, now)
            state["workerAt"] = now
            clean_receipts(state, now)

        self.store.transact(operation)


class LocalServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, app, origin, guests=False):
        self.app = app
        self.origin = origin
        self.rate_lock = threading.Lock()
        self.window = -1
        self.counts = defaultdict(int)
        self.guests = guests and not app.replay
        self.sessions = {}
        super().__init__(address, LocalHandler)

    def allow(self, address):
        with self.rate_lock:
            window = int(time.monotonic() // 60)
            if window != self.window:
                self.window = window
                self.counts.clear()
            self.counts[address] += 1
            return self.counts[address] <= 180


class LocalHandler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(10)
        super().setup()

    def log_message(self, *_):
        return

    def reply(self, status, value=None):
        body = b"" if value is None else encode(value).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Vary", "Origin")
        if self.server.origin and self.headers.get("Origin") == self.server.origin:
            self.send_header("Access-Control-Allow-Origin", self.server.origin)
            self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH, PUT, DELETE, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type, Idempotency-Key")
        self.end_headers()
        if body:
            self.wfile.write(body)

    def do_OPTIONS(self):
        allowed = self.server.origin and self.server.origin == self.headers.get("Origin")
        self.reply(204 if allowed else 403)

    def dispatch(self):
        path = urlsplit(self.path).path
        if self.command == "GET" and (path == "/" or path.startswith("/web/") or path == "/fixtures/schedule.csv"):
            root = Path(__file__).resolve().parents[1]
            asset = (root / ("web/index.html" if path == "/" else path.lstrip("/"))).resolve()
            if (asset != root / "fixtures/schedule.csv" and not asset.is_relative_to(root / "web")) or not asset.is_file():
                return self.reply(404, {"error":"Asset unavailable"})
            contents = asset.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/javascript" if asset.suffix == ".js" else
                             mimetypes.guess_type(asset.name)[0] or "application/octet-stream")
            self.send_header("Content-Length", str(len(contents)))
            self.send_header("Cache-Control", "no-cache")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(contents)
            return
        if not self.server.allow(self.client_address[0]):
            return self.reply(429, {"error": "Rate limit exceeded"})
        length_header = self.headers.get_all("Content-Length", [])
        if (self.headers.get("Transfer-Encoding") or len(length_header) > 1
                or (length_header and not re.fullmatch(r"[0-9]{1,10}", length_header[0]))):
            return self.reply(400, {"error": "Invalid request framing"})
        length = int(length_header[0]) if length_header else 0
        if length > MAX_BODY:
            return self.reply(413, {"error": "Request body too large"})
        raw_body = self.rfile.read(length)
        if len(raw_body) != length:
            return self.reply(400, {"error": "Incomplete request body"})
        actor = None
        if self.server.guests:
            host = f"127.0.0.1:{self.server.server_port}"
            if self.headers.get("Host") != host or self.headers.get("Origin", "http://"+host) != "http://"+host:
                return self.reply(403, {"error":"Local access only."})
            now = time.time()
            with self.server.rate_lock:
                sessions = self.server.sessions
                for key in list(sessions):
                    if sessions[key][0] < now:
                        del sessions[key]
                if self.command == "POST" and path == "/local/guest":
                    if self.headers.get("Origin") != "http://"+host or len(sessions) >= 32:
                        return self.reply(403, {"error":"Guest session unavailable."})
                    token = secrets.token_urlsafe(32)
                    sessions[token] = (now+86400, dict(id=secrets.token_hex(16), alias="Guest",
                                                     role="student",verified=False))
                    return self.reply(200, {"token":token})
                auth = self.headers.get("Authorization","")
                if auth.startswith("Bearer "):
                    actor = sessions.get(auth[7:], (None,None))[1]
        try:
            response = self.server.app.request(self.command, self.path, dict(self.headers), raw_body, actor)
            if self.server.guests and path == "/schedule" and response[0] == 200:
                response[1]["localGuest"] = True
        except Exception:
            logging.error("Campus Chalo request failed unexpectedly")
            response = (500, {"error": "Internal server error"})
        self.reply(*response)

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = dispatch


def lambda_handler(event, _context):
    context = event.get("requestContext", {})
    method = context.get("http", {}).get("method", "")
    if method == "OPTIONS":
        return {"statusCode": 204}
    global _lambda_app
    if _lambda_app is None:
        import boto3
        table = boto3.resource("dynamodb").Table(os.environ["CAMPUS_TABLE"])
        _lambda_app = Application(DynamoStore(table, "live", initial(False)), False)
    load_feed_secret()
    if event.get("source") == "aws.events" and event.get("detail-type") == "Scheduled Event":
        _lambda_app.refresh()
        return {"ok": True}
    claims = context.get("authorizer", {}).get("jwt", {}).get("claims", {})
    actor = live_actor(claims.get("sub"))
    try:
        raw = event.get("body") or ""
        if len(raw) > ((MAX_BODY + 2) // 3) * 4:
            status, value = 413, {"error": "Request body too large"}
        else:
            raw = base64.b64decode(raw, validate=True) if event.get("isBase64Encoded") else raw.encode()
            target = event.get("rawPath", "") + "?" + event.get("rawQueryString", "")
            status, value = _lambda_app.request(
                method, target, event.get("headers") or {}, raw, actor,
            )
    except (binascii.Error, UnicodeError):
        status, value = 400, {"error": "Malformed request body"}
    except Exception:
        logging.error("Campus Chalo request failed unexpectedly")
        status, value = 500, {"error": "Internal server error"}
    return {"statusCode": status, "headers": {"Content-Type": "application/json", "Cache-Control": "no-store"},
            "body": encode(value)}


_lambda_app = None
_secret_checked_at = None


def load_feed_secret():
    global _secret_checked_at
    secret_arn = os.environ.get("CAMPUS_FEED_SECRET_ARN")
    now = time.monotonic()
    if not secret_arn or (_secret_checked_at is not None and now - _secret_checked_at < 300):
        return
    try:
        import boto3
        response = boto3.client("secretsmanager").get_secret_value(SecretId=secret_arn)
        secret = json.loads(response["SecretString"])
        if not isinstance(secret, dict):
            raise ValueError("Feed secret must be a JSON object")
    except Exception:
        logging.error("Campus Chalo could not refresh feed configuration")
        secret = {}
    for name in FEED_ENV:
        value = secret.get(name)
        if isinstance(value, str) and value:
            os.environ[name] = value
        else:
            os.environ.pop(name, None)
    _secret_checked_at = now


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--db")
    parser.add_argument("--live", action="store_true", help="Run with provisioned local live credentials")
    parser.add_argument("--guest-preview", action="store_true", help="Allow loopback-only unverified live preview sessions")
    parser.add_argument("--origin", help="Optional local frontend origin")
    args = parser.parse_args()
    if args.origin and not re.fullmatch(r"https?://(?:localhost|127\.0\.0\.1)(?::[0-9]+)?", args.origin):
        parser.error("--origin must be a localhost origin")
    mode = "live" if args.live else "replay"
    if args.live:
        os.environ["AWS_PROFILE"] = "ai-tools"
        from .local_keys import load
        load()
        if args.guest_preview:
            os.environ["CAMPUS_PREVIEW_USAGE_DB"] = "campus-chalo-preview-usage.sqlite3"
    app = Application(
        SQLiteStore(args.db or f"campus-chalo-{mode}.sqlite3", initial(not args.live), mode),
        replay=not args.live, local_auth=args.live,
    )
    stopped = threading.Event()

    def worker():
        while not stopped.wait(30):
            try:
                app.refresh()
            except Exception:
                logging.error("Campus Chalo periodic refresh failed")

    with LocalServer(("127.0.0.1", args.port), app, args.origin,args.guest_preview) as server:
        threading.Thread(target=worker, daemon=True).start()
        print(f"Campus Chalo {mode} listening on http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            stopped.set()


if __name__ == "__main__":
    main()
