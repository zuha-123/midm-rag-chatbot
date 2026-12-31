"""Crawl the new website, validate, then switch retrieval to it. Old entries are kept (historical)."""
import json
import sqlite3
import time
from urllib.parse import urldefrag, urljoin, urlparse

from bs4 import BeautifulSoup
from sqlalchemy import select

from . import config, db, rag, seed
from .admin import fetch_page, ingest_url

SKIP = ("/student", "/_next", "/api", "/admin", "/login")
STATE = config.DATA_DIR / "site-switch.json"


def discover(limit=150):
    queue, seen, pages, failed = [seed.S], set(), [], []
    try:
        xml = BeautifulSoup(__import__("httpx").get(seed.S + "sitemap.xml", timeout=20).text, "html.parser")
        queue += [t.get_text(strip=True) for t in xml.find_all("loc")]
    except Exception as exc:
        print("sitemap unavailable, following links only:", type(exc).__name__)
    while queue and len(pages) < limit:
        url = urldefrag(queue.pop(0))[0].split("?")[0]
        if url != seed.S:
            url = url.rstrip("/")
        p = urlparse(url)
        # city landing pages are near-identical and would crowd out real answers
        if (url in seen or p.hostname != urlparse(seed.S).hostname or p.path.startswith(SKIP)
                or "courses-in-" in p.path or "." in p.path.rsplit("/", 1)[-1]):
            continue
        seen.add(url)
        try:
            _, html = fetch_page(url)
            pages.append(url)
            queue += [urljoin(url, a["href"]) for a in BeautifulSoup(html, "html.parser").find_all("a", href=True)]
        except Exception as exc:
            failed.append((url, str(exc)[:100]))
        time.sleep(1)
    return pages, failed


def backup():
    if config.DATABASE_URL.startswith("sqlite:///"):
        out = config.DATA_DIR / f"backup-{db.now():%Y%m%d-%H%M%S}.db"
        src, dst = sqlite3.connect(config.DATABASE_URL.removeprefix("sqlite:///")), sqlite3.connect(out)
        with dst:
            src.backup(dst)
        print("Backup:", out)


def sync(s):
    backup()
    pages, failed = discover()
    docs = []
    for url in pages:
        d = ingest_url(s, url)
        print(f"{d.status:8} {url} {d.note}")
        if d.status != "failed":
            docs.append(d)
        time.sleep(1)
    text = "\n".join(d.content for d in docs)
    print(f"\n{len(pages)} fetched, {len(docs)} stored, {len(failed)} fetch failures: {failed}")
    ok = not (len(docs) < 10 or "20,000" not in text or "3,000" not in text)
    s.merge(db.Setting(key="crawl.last", value=json.dumps({"time": f"{db.now():%Y-%m-%d %H:%M} UTC", "fetched": len(pages),
            "stored": len(docs), "failed": [u for u, _ in failed][:20], "passed_validation": ok})))
    s.commit()
    if len(docs) < 10 or "20,000" not in text or "3,000" not in text:
        print("VALIDATION FAILED. Nothing switched; new pages stay pending.")
        return False
    changed = {}
    new_ids = {d.id for d in docs}
    latest = {d.url for d in docs}
    for d in s.scalars(select(db.Document).where(db.Document.status.in_(rag.TRUSTED))).all():
        old_site = urlparse(d.url).hostname in ("midm.co.in", "www.midm.co.in")
        if old_site or (d.url in latest and d.id not in new_ids and d.title.endswith("MIDM")):
            changed[d.id], d.status = d.status, "historical"
    for d in docs:
        if d.status == "pending":
            changed[d.id], d.status = "pending", "website"
    added = []
    wanted = [(f"{c['name']} course", c["url"], f"{c['name']} course. {c['purpose']}.") for c in seed.COURSES]
    wanted += [(title, url, texts["en"]) for title, url, texts in seed.ANSWERS.values()]
    for c in seed.COURSES:
        s.merge(db.Course(**c, collected_on=seed.COLLECTED))
    for title, url, body in wanted:
        if not s.scalar(select(db.Document.id).where(db.Document.title == title, db.Document.status.in_(rag.TRUSTED),
                                                     db.Document.content_hash == rag.content_hash(body))):
            d = db.Document(kind="page", title=title, url=url, status="website")
            rag.set_content(s, d, body)
            s.flush()
            added.append(d.id)
    STATE.write_text(json.dumps({"changed": changed, "added": added}))
    s.commit()
    print(rag.reindex(s, "site switch"))
    return True


def rollback(s):
    state = json.loads(STATE.read_text())
    for doc_id, status in state["changed"].items():
        if d := s.get(db.Document, int(doc_id)):
            d.status = status
    for doc_id in state["added"]:
        if d := s.get(db.Document, doc_id):
            d.status = "historical"
    s.commit()
    print(rag.reindex(s, "site rollback"))
