"""Admin and scheduled crawling. Everything found is stored as PENDING: nothing goes live without approval."""
import re
import threading
import time
from datetime import timedelta
from urllib.parse import urldefrag, urljoin, urlparse

import httpx
from bs4 import BeautifulSoup
from sqlalchemy import select

from . import db, rag
from .admin import UA, fetch_page

SITES = ("https://midm-website-v3.vercel.app/",)
SKIP = re.compile(r"^/(student|_next|api|admin|login|my-profile|wp-admin|wp-json|feed)\b"
                  r"|^/digital-marketing-courses-(in-|vimannagar)|/courses-in-")  # near-identical city pages
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
DATE = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?[ -](%s)[a-z]*[ ,-]+(20\d\d)\b" % "|".join(MONTHS), re.I)
lock = threading.Lock()


def past_dates(text):
    today = db.now().date()
    found = []
    for day, month, year in DATE.findall(text):
        try:
            if type(today)(int(year), MONTHS.index(month.lower()[:3]) + 1, int(day)) < today:
                found.append(f"{day} {month} {year}")
        except ValueError:
            pass
    return sorted(set(found))


def sitemap_urls(site):
    urls, maps = [], [urljoin(site, "/sitemap.xml")]
    for _ in range(8):
        if not maps:
            break
        try:
            r = httpx.get(maps.pop(0), headers={"User-Agent": UA}, timeout=20)
            r.raise_for_status()
        except httpx.HTTPError:
            continue
        for loc in BeautifulSoup(r.text, "html.parser").find_all("loc"):
            url = loc.get_text(strip=True)
            (maps if url.endswith(".xml") and urlparse(url).hostname == urlparse(site).hostname else urls).append(url)
    return urls


def discover(site, limit, pause=1.0):
    """Yields (url, final_url, html, error)."""
    host = urlparse(site).hostname
    queue, seen, count = [site, *sitemap_urls(site)], set(), 0
    while queue and count < limit:
        url = urldefrag(queue.pop(0))[0].split("?")[0]
        p = urlparse(url)
        key = url.rstrip("/")
        if (key in seen or p.hostname != host or p.scheme != "https" or SKIP.search(p.path)
                or "." in p.path.rstrip("/").rsplit("/", 1)[-1]):
            continue
        seen.add(key)
        count += 1
        try:
            final, html = fetch_page(url)
            queue += [urljoin(final, a["href"]) for a in BeautifulSoup(html, "html.parser").find_all("a", href=True)]
            yield url, final, html, ""
        except Exception as exc:
            yield url, url, "", str(exc)[:120]
        time.sleep(pause)


def store(s, final, html):
    """Returns new | changed | unchanged | duplicate | empty."""
    title, text = rag.clean_html(html)
    cleaned = rag.strip_injections(text)[0]
    if len(cleaned) < 40:
        return "empty"
    digest = rag.content_hash(cleaned)
    same_url = s.scalars(select(db.Document).where(db.Document.url == final, db.Document.kind == "page")).all()
    if any(d.content_hash == digest for d in same_url):
        return "unchanged"
    if rag.duplicate_of(s, text):
        return "duplicate"
    doc = next((d for d in same_url if d.status == "pending"), None) or db.Document(kind="page", url=final, status="pending")
    doc.title, doc.note = (title or final)[:300], ""
    rag.set_content(s, doc, text)
    notes = [doc.note] if doc.note else []
    if same_url:
        notes.append("Changed since the last crawl. Approving it retires the older entry with the same title and address.")
    if old := past_dates(cleaned):
        notes.append(f"Contains past dates ({', '.join(old[:4])}): check before approving.")
    doc.note = " ".join(notes)
    s.commit()
    return "changed" if same_url else "new"


def run(site, trigger="manual", limit=80, pause=1.0, run_id=None):
    if not lock.acquire(blocking=False):
        return None
    try:
        with db.SessionLocal() as s:
            record = db.CrawlRun(site=site, trigger=trigger, result={})
            s.add(record)
            s.commit()
            result = {"new": [], "changed": [], "unchanged": [], "duplicate": [], "empty": [], "failed": []}
            try:
                for url, final, html, error in discover(site, limit, pause):
                    if error:
                        result["failed"].append(f"{url}: {error}")
                    else:
                        result[store(s, final, html)].append(final)
                    record.result = {k: list(v) for k, v in result.items()}
                    s.commit()
                fetched = sum(len(v) for k, v in result.items() if k != "failed")
                record.status = "done" if fetched else "failed"
            except Exception as exc:
                s.rollback()
                record.status, record.result = "failed", {**result, "error": type(exc).__name__}
                db.log.warning("crawl failed: %s", type(exc).__name__)
            record.finished_at = db.now()
            s.commit()
            return record.id
    finally:
        lock.release()


def setting(s, key, default):
    row = s.get(db.Setting, key)
    return row.value if row else default


def run_if_due():
    with db.SessionLocal() as s:
        hours = int(setting(s, "crawl.interval_hours", "0"))
        site = setting(s, "crawl.site", SITES[0])
        last = s.scalar(select(db.CrawlRun.started_at).order_by(db.CrawlRun.id.desc()).limit(1))
    if hours and site in SITES and (not last or db.now() - last >= timedelta(hours=hours)):
        run(site, "scheduled")
