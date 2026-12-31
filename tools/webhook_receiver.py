"""Example receiver: checks the signature and timestamp and ignores repeated events.

    set WEBHOOK_SECRET to the same value as backend/.env, then: python tools/webhook_receiver.py
    and in backend/.env: WEBHOOK_URL=http://127.0.0.1:9100/
"""
import hashlib
import hmac
import json
import os
import sqlite3
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

SECRET = os.environ.get("WEBHOOK_SECRET", "")
seen = sqlite3.connect("webhook_seen.db")
seen.execute("CREATE TABLE IF NOT EXISTS seen(event_id TEXT PRIMARY KEY)")


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        if not 0 < length <= 10_000:
            return self.reply(400)
        body = self.rfile.read(length)
        stamp = self.headers.get("X-MIDM-Timestamp", "")
        expected = "sha256=" + hmac.new(SECRET.encode(), stamp.encode() + b"." + body, hashlib.sha256).hexdigest()
        if not stamp.isdigit() or abs(time.time() - int(stamp)) > 300 or not hmac.compare_digest(
                expected.encode(), self.headers.get("X-MIDM-Signature", "").encode()):
            return self.reply(401)
        event = json.loads(body)
        try:
            with seen:
                seen.execute("INSERT INTO seen VALUES (?)", (event["event_id"],))
            print("new event:", event)
        except sqlite3.IntegrityError:
            print("duplicate ignored:", event["event_id"])
        self.reply(200)

    def reply(self, code):
        self.send_response(code)
        self.send_header("Content-Length", "0")
        self.end_headers()


if len(SECRET) < 32:
    raise SystemExit("Set WEBHOOK_SECRET (32+ characters) first")
HTTPServer(("127.0.0.1", 9100), Handler).serve_forever()
