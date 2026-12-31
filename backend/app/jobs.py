"""One background thread: webhook retries, scheduled crawl, data retention."""
import time

from . import crawler, db, notify, retention


def worker(stop):
    last_retention = None
    while not stop.wait(30):
        for job in (notify.deliver_due, crawler.run_if_due):
            try:
                job()
            except Exception as exc:
                db.log.warning("background job %s: %s", job.__name__, type(exc).__name__)
        if last_retention is None or time.monotonic() - last_retention > 86_400:
            last_retention = time.monotonic()
            try:
                with db.SessionLocal() as s:
                    retention.apply(s)
            except Exception as exc:
                db.log.warning("retention job: %s", type(exc).__name__)
