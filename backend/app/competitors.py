"""Competitor research for admins. Public pages only; robots.txt is obeyed.

Anything found automatically is marked UNVERIFIED until a person confirms it. None of this is ever
given to the chatbot.
"""
import ipaddress
import re
import socket
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import httpx
from bs4 import BeautifulSoup
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, select

from . import db, rag, security
from .admin import UA, audit

router = APIRouter(prefix="/api/admin")
read, write = security.require("read"), security.require("write")
PRICE = re.compile(r"(?:₹|\bRs\.?|\bINR)\s?\d[\d,]*(?:\s?(?:/-|lakhs?|k\b))?", re.I)


def public_address(host):
    """Refuse private, loopback and link-local targets (SSRF). Returns one checked IP."""
    try:
        addresses = {a[4][0] for a in socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)}
    except OSError:
        raise ValueError("The website address could not be resolved")
    if not addresses or not all(ipaddress.ip_address(a).is_global for a in addresses):
        raise ValueError("That address is not a public website")
    return sorted(addresses, key=lambda a: ":" in a)[0]


def checked_get(client, url):
    """Connects to the address that was checked, so DNS cannot change in between."""
    p = urlparse(url)
    if p.scheme != "https" or not p.hostname or p.port not in (None, 443) or p.username:
        raise ValueError("Only normal https:// websites are allowed")
    ip = public_address(p.hostname)
    target = httpx.URL(url).copy_with(host=ip)
    request = client.build_request("GET", target, headers={"Host": p.hostname}, extensions={"sni_hostname": p.hostname})
    response = client.send(request, stream=True)
    try:
        body = b""
        for chunk in response.iter_bytes():
            body += chunk
            if len(body) > 3_000_000:
                raise ValueError("Page is too large")
    finally:
        response.close()
    return response.status_code, response.headers, body.decode(response.encoding or "utf-8", errors="replace")


def fetch(url):
    with httpx.Client(headers={"User-Agent": UA}, timeout=20, trust_env=False) as client:
        status, headers, text = checked_get(client, urljoin(url, "/robots.txt"))
        if status >= 500 or status in (401, 403):
            raise ValueError("robots.txt unavailable; not reading this site")
        rules = RobotFileParser()
        rules.parse(text.splitlines() if status == 200 else [])
        for _ in range(4):
            if not rules.can_fetch(UA, url):
                raise ValueError("The site's robots.txt does not allow this page")
            status, headers, text = checked_get(client, url)
            if status in (301, 302, 303, 307, 308):
                nxt = urljoin(url, headers.get("location", ""))
                if (urlparse(nxt).hostname or "").removeprefix("www.") != (urlparse(url).hostname or "").removeprefix("www."):
                    raise ValueError("Redirects to another website; add that address instead")
                url = nxt
                continue
            if status != 200 or "html" not in headers.get("content-type", ""):
                raise ValueError(f"Could not read the page (HTTP {status})")
            return url, text
        raise ValueError("Too many redirects")


def analyse(html):
    title, text = rag.clean_html(html)
    lines = text.splitlines()
    soup = BeautifulSoup(html, "html.parser")
    headings = [h.get_text(" ", strip=True) for h in soup.find_all(["h1", "h2", "h3"])]
    return {"title": title[:200],
            "courses": list(dict.fromkeys(h[:160] for h in headings if re.search(r"course|training|program|certificat", h, re.I)))[:20],
            "prices": list(dict.fromkeys(line[:200] for line in lines if PRICE.search(line)))[:15]}


class CompetitorIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    website: str = Field(max_length=500, pattern=r"^https://[^\s]+$")
    notes: str = Field(default="", max_length=2000)


class CourseIn(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    midm_course: str = Field(default="", pattern="^(|digital-marketing|seo|google-ppc|web-analytics|social-media|performance)$")
    price: str = Field(default="", max_length=80)
    duration: str = Field(default="", max_length=80)
    source_url: str = Field(default="", max_length=500, pattern=r"^($|https?://[^\s]+)$")
    verified: bool = False


def course_json(c):
    return {"id": c.id, "competitor_id": c.competitor_id, "name": c.name, "midm_course": c.midm_course, "price": c.price,
            "duration": c.duration, "source_url": c.source_url, "verified": c.verified, "checked_at": c.checked_at.isoformat() + "Z"}


def competitor_json(s, c):
    courses = s.scalars(select(db.CompetitorCourse).where(db.CompetitorCourse.competitor_id == c.id))
    return {"id": c.id, "name": c.name, "website": c.website, "notes": c.notes, "check_result": c.check_result,
            "last_checked": c.last_checked.isoformat() + "Z" if c.last_checked else "",
            "courses": [course_json(x) for x in courses]}


def get(s, model, key):
    row = s.get(model, key)
    if not row:
        raise HTTPException(404)
    return row


@router.get("/competitors")
def listing(user=Depends(read), s=Depends(security.get_db)):
    return [competitor_json(s, c) for c in s.scalars(select(db.Competitor).order_by(db.Competitor.name))]


@router.post("/competitors")
def add(body: CompetitorIn, user=Depends(write), s=Depends(security.get_db)):
    c = db.Competitor(**body.model_dump(), check_result={})
    s.add(c)
    audit(s, user, "competitor_added", body.name)
    s.commit()
    return competitor_json(s, c)


@router.put("/competitors/{competitor_id}")
def change(competitor_id: int, body: CompetitorIn, user=Depends(write), s=Depends(security.get_db)):
    c = get(s, db.Competitor, competitor_id)
    c.name, c.website, c.notes = body.name, body.website, body.notes
    s.commit()
    return competitor_json(s, c)


@router.delete("/competitors/{competitor_id}")
def remove(competitor_id: int, user=Depends(write), s=Depends(security.get_db)):
    c = get(s, db.Competitor, competitor_id)
    s.execute(delete(db.CompetitorCourse).where(db.CompetitorCourse.competitor_id == c.id))
    audit(s, user, "competitor_deleted", c.name)
    s.delete(c)
    s.commit()
    return {"ok": True}


@router.post("/competitors/{competitor_id}/check")
def check(competitor_id: int, user=Depends(write), s=Depends(security.get_db)):
    security.rate_limit(f"competitor:{user.id}", 10)
    c = get(s, db.Competitor, competitor_id)
    try:
        url, html = fetch(c.website)
        c.check_result = {"ok": True, "source": url, **analyse(html)}
    except (ValueError, httpx.HTTPError) as exc:
        c.check_result = {"ok": False, "error": str(exc)[:200] or type(exc).__name__}
    c.last_checked = db.now()
    audit(s, user, "competitor_checked", c.name)
    s.commit()
    return competitor_json(s, c)


@router.post("/competitors/{competitor_id}/courses")
def add_course(competitor_id: int, body: CourseIn, user=Depends(write), s=Depends(security.get_db)):
    get(s, db.Competitor, competitor_id)
    if body.verified and not body.source_url:
        raise HTTPException(422, "A verified entry needs its source link")
    row = db.CompetitorCourse(competitor_id=competitor_id, **body.model_dump())
    s.add(row)
    s.commit()
    return course_json(row)


@router.delete("/competitor-courses/{course_id}")
def remove_course(course_id: int, user=Depends(write), s=Depends(security.get_db)):
    s.delete(get(s, db.CompetitorCourse, course_id))
    s.commit()
    return {"ok": True}


@router.get("/comparison")
def comparison(user=Depends(read), s=Depends(security.get_db)):
    midm = {c.slug: c for c in s.scalars(select(db.Course))}
    out = []
    for row, competitor in s.execute(select(db.CompetitorCourse, db.Competitor)
                                     .join(db.Competitor, db.Competitor.id == db.CompetitorCourse.competitor_id)
                                     .order_by(db.CompetitorCourse.midm_course, db.Competitor.name)).all():
        ours = midm.get(row.midm_course)
        out.append({"midm_course": ours.name if ours else "", "midm_price": (ours.fee if ours else "") or "not entered",
                    "competitor": competitor.name, **course_json(row)})
    return out
