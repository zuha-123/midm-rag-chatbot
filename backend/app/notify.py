"""Signed webhooks with a database outbox, so retries survive restarts. No personal data is sent."""
import hashlib
import hmac
import json
import smtplib
import ssl
import threading
import time
from datetime import timedelta
from email.message import EmailMessage
from urllib.parse import urlparse

import httpx
from sqlalchemy import select

from . import config, db

MAX_ATTEMPTS = 8
lock = threading.Lock()


def enqueue(s, event, enquiry_id, status="new", key=""):
    """Call before commit: the event is saved together with the change."""
    if config.WEBHOOK_URL:
        event_id = f"{event}:{enquiry_id}{':' + key if key else ''}"
        s.merge(db.WebhookEvent(event_id=event_id, event=event, enquiry_id=enquiry_id, status=status))


def deliver_due():
    url, secret = config.WEBHOOK_URL, config.WEBHOOK_SECRET
    u = urlparse(url)
    if len(secret) < 32 or not (u.scheme == "https" or u.hostname in ("127.0.0.1", "localhost")):
        return
    if not lock.acquire(blocking=False):
        return
    try:
        with db.SessionLocal() as s:
            due = s.scalars(select(db.WebhookEvent).where(db.WebhookEvent.state == "pending",
                                                          db.WebhookEvent.next_try <= db.now()).limit(20)).all()
            for e in due:
                body = json.dumps({"event_id": e.event_id, "event": e.event, "enquiry_id": e.enquiry_id, "status": e.status})
                stamp = str(int(time.time()))
                sign = hmac.new(secret.encode(), f"{stamp}.{body}".encode(), hashlib.sha256).hexdigest()
                e.attempts += 1
                try:
                    httpx.post(url, content=body, timeout=5, headers={"Content-Type": "application/json",
                               "X-MIDM-Timestamp": stamp, "X-MIDM-Signature": f"sha256={sign}"}).raise_for_status()
                    e.state = "sent"
                except httpx.HTTPError as exc:
                    e.last_error = type(exc).__name__
                    e.state = "failed" if e.attempts >= MAX_ATTEMPTS else "pending"
                    e.next_try = db.now() + timedelta(seconds=30 * 2 ** e.attempts)
                s.commit()
    finally:
        lock.release()


def verify_signature(secret, body, timestamp, signature, tolerance=300):
    """For the receiving side: reject forged or old requests."""
    try:
        fresh = abs(time.time() - int(timestamp)) <= tolerance
    except ValueError:
        return False
    expected = "sha256=" + hmac.new(secret.encode(), f"{timestamp}.{body}".encode(), hashlib.sha256).hexdigest()
    return fresh and hmac.compare_digest(expected.encode(), signature.encode())


def email_admin(subject):
    """Optional free e-mail notice through any SMTP account. Carries no student details."""
    if not (config.SMTP_HOST and config.NOTIFY_EMAIL):
        return
    message = EmailMessage()
    message["Subject"], message["To"] = subject, config.NOTIFY_EMAIL
    message["From"] = config.SMTP_USER or config.NOTIFY_EMAIL
    message.set_content("A new request is waiting. Sign in to the MIDM admin panel to see it.")
    try:
        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=10) as server:
            server.starttls(context=ssl.create_default_context())
            if config.SMTP_USER:
                server.login(config.SMTP_USER, config.SMTP_PASSWORD)
            server.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        db.log.warning("notification email failed: %s", type(exc).__name__)
