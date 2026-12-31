"""All routes here require an admin session; writes also require the CSRF token."""
import csv
import io
import json
import re
import time
from collections import Counter
from datetime import datetime, timedelta
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import httpx
from fastapi import APIRouter, BackgroundTasks, Cookie, Depends, File, HTTPException, Request, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from . import config, db, files, nlu, notify, rag, retention, security, seed

router = APIRouter(prefix="/api/admin")
read, write, manage = security.require("read"), security.require("write"), security.require("users")
UA = "MIDM-Assistant-Indexer/1.0"


def audit(s, user, action, detail=""):
    s.add(db.AuditLog(user=user.username, action=action, detail=str(detail)[:300]))


class Login(BaseModel):
    username: str = Field(max_length=64)
    password: str = Field(max_length=200)


@router.post("/login")
def login(body: Login, request: Request, response: Response, s=Depends(security.get_db)):
    security.rate_limit(f"login:{security.client_ip(request)}", 10, 300)
    user, token, csrf = security.login(s, body.username, body.password)
    response.set_cookie("midm_admin_session", token, httponly=True, secure=config.COOKIE_SECURE, samesite="strict",
                        max_age=config.SESSION_HOURS * 3600, path="/api/admin")
    return {"username": user.username, "role": user.role, "csrf": csrf}


@router.get("/me")
def me(user=Depends(read)):
    return {"username": user.username, "role": user.role, "csrf": user.csrf}


@router.post("/logout")
def logout(response: Response, admin_session: str = Cookie(default="", alias="midm_admin_session"), user=Depends(read), s=Depends(security.get_db)):
    s.query(db.AdminSession).filter_by(token_hash=security.token_hash(admin_session)).delete()
    audit(s, user, "logout")
    s.commit()
    response.delete_cookie("midm_admin_session", path="/api/admin")
    return {"ok": True}


# ---------- knowledge base ----------
def doc_json(d, full=False):
    out = {k: getattr(d, k) for k in ("id", "kind", "title", "url", "language", "status", "note")}
    out.update(collected_at=d.collected_at.isoformat(), updated_at=d.updated_at.isoformat(), chunks=len(d.chunks))
    if full:
        out["content"] = d.content
    return out


class DocIn(BaseModel):
    title: str = Field(min_length=3, max_length=300)
    content: str = Field(min_length=10, max_length=100_000)
    url: str = Field(default="", max_length=500, pattern=r"^($|https?://)")
    kind: str = Field(default="faq", pattern="^(faq|page|pdf|file)$")
    language: str = Field(default="en", pattern="^(en|hi|mr)$")


class Status(BaseModel):
    status: str = Field(pattern="^(approved|pending|conflict|historical)$")


@router.get("/documents")
def documents(status: str = "", user=Depends(read), s=Depends(security.get_db)):
    stmt = select(db.Document).order_by(db.Document.updated_at.desc())
    if status:
        stmt = stmt.where(db.Document.status == status)
    return [doc_json(d) for d in s.scalars(stmt)]


@router.get("/documents/{doc_id}")
def document(doc_id: int, user=Depends(read), s=Depends(security.get_db)):
    d = s.get(db.Document, doc_id)
    if not d:
        raise HTTPException(404)
    return doc_json(d, full=True)


def save(s, d, text, pages=None):
    if rag.duplicate_of(s, text, d.id or 0):
        raise HTTPException(409, "Identical content already exists")
    rag.set_content(s, d, text, pages)


@router.post("/documents")
def add_document(body: DocIn, user=Depends(write), s=Depends(security.get_db)):
    d = db.Document(kind=body.kind, title=body.title, url=body.url, language=body.language, status="pending")
    save(s, d, body.content)
    audit(s, user, "faq_created" if body.kind == "faq" else "document_created", body.title)
    s.commit()
    return doc_json(d)


@router.put("/documents/{doc_id}")
def edit_document(doc_id: int, body: DocIn, user=Depends(write), s=Depends(security.get_db)):
    d = s.get(db.Document, doc_id)
    if not d:
        raise HTTPException(404)
    d.title, d.url, d.language = body.title, body.url, body.language
    save(s, d, body.content)
    d.status = "pending"  # every edit needs approval again
    audit(s, user, "document_edited", body.title)
    s.commit()
    return {**doc_json(d), "index": rag.reindex(s, "edit")}


@router.post("/documents/{doc_id}/status")
def set_status(doc_id: int, body: Status, user=Depends(write), s=Depends(security.get_db)):
    d = s.get(db.Document, doc_id)
    if not d:
        raise HTTPException(404)
    d.status = body.status
    if body.status == "approved" and d.url and d.kind == "page":  # the newer copy of a web page replaces the older
        for old in s.scalars(select(db.Document).where(db.Document.url == d.url, db.Document.kind == "page",
                                                       db.Document.title == d.title, db.Document.id != d.id,
                                                       db.Document.status.in_(rag.TRUSTED))):
            old.status, old.note = "historical", f"Replaced by document #{d.id}"
    audit(s, user, "document_status", f"{d.title} -> {body.status}")
    s.commit()
    return {**doc_json(d), "index": rag.reindex(s, "status")}


@router.delete("/documents/{doc_id}")
def delete_document(doc_id: int, user=Depends(write), s=Depends(security.get_db)):
    d = s.get(db.Document, doc_id)
    if not d:
        raise HTTPException(404)
    audit(s, user, "document_deleted", d.title)
    s.delete(d)
    s.commit()
    return {"index": rag.reindex(s, "delete")}


@router.post("/reindex")
def reindex(user=Depends(write), s=Depends(security.get_db)):
    audit(s, user, "reindex")
    return {"index": rag.reindex(s, "manual")}


@router.post("/upload")
def upload(file: UploadFile = File(...), user=Depends(write), s=Depends(security.get_db)):
    limit = config.MAX_UPLOAD_MB * 1024 * 1024
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, "File too large")
    name = re.sub(r"[^\w .-]", "_", file.filename or "upload")[-200:]
    ext = name.rsplit(".", 1)[-1].lower()
    if not files.looks_like(ext, data):
        raise HTTPException(415, "Allowed: PDF, DOC, DOCX, XLSX, XLS, CSV, JSON, TXT. The content must match the file type.")
    d = db.Document(kind="pdf" if ext == "pdf" else "file", title=name, status="pending")
    try:
        if ext == "pdf":
            pages = rag.extract_pdf(data)
            save(s, d, "\n".join(t for _, t in pages), pages)
        else:
            text = files.extract(ext, data)
            if not text.strip():
                raise ValueError("No text found in file")
            save(s, d, text)
    except HTTPException:
        raise
    except Exception as exc:
        d.status, d.note = "failed", f"{type(exc).__name__}: {str(exc)[:200]}"
        s.add(d)
    audit(s, user, "document_uploaded", name)
    s.commit()
    return doc_json(d)


def fetch_page(url):
    """HTTPS MIDM pages only; obeys robots.txt; redirects are re-checked (blocks SSRF)."""
    def check(u):
        p = urlparse(u)
        if p.scheme != "https" or p.hostname not in config.ALLOWED_INGEST_HOSTS or p.port not in (None, 443):
            raise ValueError("Only https pages of midm-website-v3.vercel.app are allowed")

    check(url)
    with httpx.Client(headers={"User-Agent": UA}, timeout=20) as client:
        robots_url = urljoin(url, "/robots.txt")
        r = client.get(robots_url)
        if r.status_code >= 500 or r.status_code in (401, 403):
            raise ValueError("robots.txt unavailable; not crawling")
        rules = RobotFileParser()
        rules.parse(r.text.splitlines() if r.status_code == 200 else [])
        for _ in range(4):
            if not rules.can_fetch(UA, url):
                raise ValueError("Disallowed by robots.txt")
            r = client.get(url)
            if not r.is_redirect:
                break
            url = urljoin(url, r.headers["location"])
            check(url)
        r.raise_for_status()
        if "html" not in r.headers.get("content-type", "") or len(r.content) > 3_000_000:
            raise ValueError("Not a reasonably sized HTML page")
        return url, r.text


def ingest_url(s, url):
    d = db.Document(kind="page", title=url[:300], url=url, status="pending")
    try:
        final, html = fetch_page(url)
        title, text = rag.clean_html(html)
        d.title, d.url = (title or final)[:300], final
        existing = s.scalar(select(db.Document).where(db.Document.url == final, db.Document.kind == "page"))
        if rag.duplicate_of(s, text, existing.id if existing else 0):
            raise ValueError("Duplicate content")
        if existing and existing.content_hash == rag.content_hash(rag.strip_injections(text)[0]):
            return existing
        if existing:
            d.note = f"Newer crawl of document #{existing.id}; approve this and delete the old one."
        rag.set_content(s, d, text)
    except Exception as exc:
        d.status, d.note = "failed", str(exc)[:200]
        s.add(d)
    s.commit()
    return d


class Url(BaseModel):
    url: str = Field(max_length=500)


@router.post("/add-url")
def add_url(body: Url, user=Depends(write), s=Depends(security.get_db)):
    audit(s, user, "url_added", body.url)
    return doc_json(ingest_url(s, body.url))


@router.get("/conflicts")
def conflicts(user=Depends(read)):
    return [{"topic": t, "detail": d} for t, d in seed.CONFLICTS]


class CourseIn(BaseModel):
    fee: str = Field(default="", max_length=100)
    duration: str = Field(default="", max_length=100)
    purpose: str = Field(min_length=5, max_length=500)


@router.get("/courses")
def courses(user=Depends(read), s=Depends(security.get_db)):
    return [{"slug": c.slug, "name": c.name, "fee": c.fee, "duration": c.duration, "purpose": c.purpose} for c in s.scalars(select(db.Course))]


@router.put("/courses/{slug}")
def edit_course(slug: str, body: CourseIn, user=Depends(write), s=Depends(security.get_db)):
    c = s.get(db.Course, slug)
    if not c:
        raise HTTPException(404)
    c.fee, c.duration, c.purpose = body.fee, body.duration, body.purpose
    audit(s, user, "course_updated", f"{slug} fee={body.fee} duration={body.duration}")
    s.commit()
    return {"ok": True}


# ---------- questions, feedback, enquiries ----------
def parse_range(days: int, start: str, end: str):
    try:
        if start and end:
            return datetime.fromisoformat(start), datetime.fromisoformat(end) + timedelta(days=1)
    except ValueError:
        raise HTTPException(422, "Dates must be YYYY-MM-DD")
    days = max(1, min(days, 3650))
    today = (db.now() + timedelta(minutes=330)).replace(hour=0, minute=0, second=0, microsecond=0)  # IST day
    return today - timedelta(days=days - 1, minutes=330), db.now() + timedelta(seconds=1)


def filtered(s, days, start, end, language="", intent="", course="", status="", q="", feedback=""):
    a, b = parse_range(days, start, end)
    stmt = (select(db.Message, db.Feedback).outerjoin(db.Feedback, db.Feedback.message_id == db.Message.id)
            .where(db.Message.created_at >= a, db.Message.created_at < b).order_by(db.Message.id.desc()))
    for column, value in ((db.Message.language, language), (db.Message.intent, intent), (db.Message.course, course), (db.Message.status, status)):
        if value:
            stmt = stmt.where(column == value)
    if q:
        stmt = stmt.where(db.Message.question.contains(q, autoescape=True))
    if feedback in ("helpful", "unhelpful"):
        stmt = stmt.where(db.Feedback.helpful == (feedback == "helpful"))
    return s.execute(stmt).all()


def msg_json(m, f):
    return {"id": m.id, "conversation": m.conversation_id, "question": m.question, "answer": m.answer, "intent": m.intent,
            "language": m.language, "course": m.course, "sources": m.sources, "confidence": m.confidence, "status": m.status,
            "needs_human": m.needs_human, "time": m.created_at.isoformat() + "Z",
            "feedback": None if not f else ("helpful" if f.helpful else "unhelpful"), "comment": f.comment if f else ""}


@router.get("/messages")
def messages(days: int = 30, start: str = "", end: str = "", language: str = "", intent: str = "", course: str = "", status: str = "",
             q: str = "", feedback: str = "", user=Depends(read), s=Depends(security.get_db)):
    return [msg_json(*r) for r in filtered(s, days, start, end, language, intent, course, status, q, feedback)[:500]]


class Review(BaseModel):
    needs_human: bool | None = None
    verified_answer: str | None = Field(default=None, min_length=5, max_length=5000)


@router.post("/messages/{message_id}/review")
def review(message_id: int, body: Review, user=Depends(write), s=Depends(security.get_db)):
    m = s.get(db.Message, message_id)
    if not m:
        raise HTTPException(404)
    if body.needs_human is not None:
        m.needs_human = body.needs_human
    if body.verified_answer:
        # becomes a pending FAQ: it is not trusted until approved in the knowledge base
        d = db.Document(kind="faq", title=m.question[:300], status="pending", language="en" if m.language == "hinglish" else m.language)
        rag.set_content(s, d, body.verified_answer)
        audit(s, user, "faq_from_question", m.question)
    s.commit()
    return {"ok": True}


class EnquiryStatus(BaseModel):
    status: str = Field(pattern="^(new|contacted|interested|counselling|follow_up|converted|not_interested|in_progress|resolved|closed)$")


@router.get("/enquiries")
def enquiries(user=Depends(write), s=Depends(security.get_db)):
    cols = ("id", "name", "phone", "email", "course", "branch", "contact_time", "status")
    extra = ("request_type", "education", "profession", "message", "follow_up", "notes", "conversation_id", "consent_text")
    rows = s.execute(select(db.Enquiry, db.EnquiryDetail).outerjoin(db.EnquiryDetail, db.EnquiryDetail.enquiry_id == db.Enquiry.id)
                     .order_by(db.Enquiry.id.desc())).all()
    return [{**{c: getattr(e, c) for c in cols}, **{c: getattr(x, c) if x else "" for c in extra},
             "time": e.created_at.isoformat() + "Z", "consent_at": e.consent_at.isoformat() + "Z"} for e, x in rows]


class FollowUp(BaseModel):
    note: str = Field(default="", max_length=500)
    follow_up: str = Field(default="", pattern=r"^($|\d{4}-\d{2}-\d{2})$")


@router.post("/enquiries/{enquiry_id}/follow-up")
def follow_up(enquiry_id: int, body: FollowUp, user=Depends(write), s=Depends(security.get_db)):
    if not s.get(db.Enquiry, enquiry_id):
        raise HTTPException(404)
    x = s.get(db.EnquiryDetail, enquiry_id)
    if not x:  # enquiry saved before this feature: no consent text to claim
        x = db.EnquiryDetail(enquiry_id=enquiry_id, notes="")
        s.add(x)
    if body.note.strip():
        x.notes = f"{x.notes or ''}[{db.now():%Y-%m-%d} UTC] {body.note.strip()}\n"
    if body.follow_up:
        x.follow_up = body.follow_up
    text = ". ".join(t for t in (body.note.strip(), f"Follow-up: {body.follow_up}" if body.follow_up else "") if t)
    if text:
        s.add(db.RequestEvent(enquiry_id=enquiry_id, kind="note", text=text, user=user.username))
    audit(s, user, "enquiry_follow_up", f"#{enquiry_id}")
    s.commit()
    return {"ok": True}


@router.post("/enquiries/{enquiry_id}")
def update_enquiry(enquiry_id: int, body: EnquiryStatus, tasks: BackgroundTasks, user=Depends(write), s=Depends(security.get_db)):
    e = s.get(db.Enquiry, enquiry_id)
    if not e:
        raise HTTPException(404)
    if e.status != body.status:
        s.add(db.RequestEvent(enquiry_id=e.id, kind="status", text=f"{e.status} -> {body.status}", user=user.username))
    e.status = body.status
    audit(s, user, "enquiry_status", f"#{e.id} -> {body.status}")
    notify.enqueue(s, "lead.status_changed", e.id, body.status, str(int(db.now().timestamp() * 1000)))
    s.commit()
    tasks.add_task(notify.deliver_due)
    return {"ok": True}


@router.delete("/enquiries/{enquiry_id}")
def delete_enquiry(enquiry_id: int, user=Depends(write), s=Depends(security.get_db)):
    e = s.get(db.Enquiry, enquiry_id)
    if not e:
        raise HTTPException(404)
    retention.delete_enquiries(s, [e.id])
    audit(s, user, "enquiry_deleted", f"#{enquiry_id}")
    s.commit()
    return {"ok": True}


# ---------- analytics ----------
def group_questions(rows):
    """Greedy grouping by keyword overlap (Jaccard >= 0.6)."""
    groups = []
    for m in rows:
        words = set(nlu.keywords(m.question))
        if not words:
            continue
        for g in groups:
            if len(words & g["words"]) / len(words | g["words"]) >= 0.6:
                g["count"] += 1
                break
        else:
            groups.append({"words": words, "question": m.question, "count": 1, "intent": m.intent})
    return [{k: g[k] for k in ("question", "count", "intent")} for g in sorted(groups, key=lambda g: -g["count"])[:10]]


def pairs(counter, top=12):
    return [{"name": k, "value": v} for k, v in counter.most_common(top)]


@router.get("/analytics")
def analytics(days: int = 30, start: str = "", end: str = "", language: str = "", intent: str = "", course: str = "",
              user=Depends(read), s=Depends(security.get_db)):
    rows = filtered(s, days, start, end, language, intent, course)
    msgs = [m for m, _ in rows]
    a, b = parse_range(days, start, end)
    ist = lambda t: t + timedelta(minutes=330)
    conv_ids = {m.conversation_id for m in msgs}
    session_of = dict(s.execute(select(db.Conversation.id, db.Conversation.session_id).where(db.Conversation.id.in_(conv_ids))).all())
    enquiry_stmt = select(db.Enquiry).where(db.Enquiry.created_at >= a, db.Enquiry.created_at < b)
    if course:
        enquiry_stmt = enquiry_stmt.where(db.Enquiry.course == course)
    enq = s.scalars(enquiry_stmt).all()
    daily, visitors, latency, weekly, monthly, heat = {}, {}, {}, Counter(), Counter(), Counter()
    usage, negative = Counter(), Counter()
    for m, f in rows:
        t = ist(m.created_at)
        day = t.date().isoformat()
        daily.setdefault(day, set()).add(m.conversation_id)
        visitors.setdefault(day, set()).add(session_of.get(m.conversation_id))
        latency.setdefault(day, []).append(m.response_ms)
        weekly["%d-W%02d" % t.isocalendar()[:2]] += 1
        monthly[t.strftime("%Y-%m")] += 1
        heat[(t.weekday(), t.hour)] += 1
        usage.update(src["title"] for src in m.sources)
        if f and not f.helpful:
            negative[m.intent] += 1
    bad = [m for m in msgs if m.status in ("unanswered", "low_confidence")]
    helpful = sum(1 for _, f in rows if f and f.helpful)
    unhelpful = sum(1 for _, f in rows if f and not f.helpful)
    opened = s.query(db.AnalyticsEvent).filter(db.AnalyticsEvent.name == "enquiry_form_opened", db.AnalyticsEvent.created_at >= a, db.AnalyticsEvent.created_at < b).count()
    hours = Counter()
    for (_, h), v in heat.items():
        hours[h] += v
    courses = Counter(m.course for m in msgs if m.course)
    langs = Counter(m.language for m in msgs)
    enquiry_courses = Counter(e.course or "not specified" for e in enq)
    return {
        "totals": {"conversations": len(conv_ids), "questions": len(msgs), "sessions": len(set(session_of.values())),
                   "unanswered": len(bad), "enquiries": len(enq), "converted": sum(e.status == "converted" for e in enq),
                   "failure_rate": round(100 * len(bad) / len(msgs), 1) if msgs else None},
        "daily": [{"name": d, "conversations": len(v), "visitors": len(visitors[d])} for d, v in sorted(daily.items())],
        "weekly": [{"name": k, "value": v} for k, v in sorted(weekly.items())],
        "monthly": [{"name": k, "value": v} for k, v in sorted(monthly.items())],
        "courses": pairs(courses), "languages": pairs(langs), "intents": pairs(Counter(m.intent for m in msgs)),
        "unanswered": [{"name": g["question"][:40], "value": g["count"]} for g in group_questions(bad)],
        "feedback": [{"name": "Helpful", "value": helpful}, {"name": "Unhelpful", "value": unhelpful}],
        "heatmap": [{"day": d, "hour": h, "value": v} for (d, h), v in heat.items()],
        "enquiry_courses": pairs(enquiry_courses),
        "funnel": [{"name": "Visitors who asked", "value": len(set(session_of.values()))}, {"name": "Enquiry form opened", "value": opened},
                   {"name": "Enquiries submitted", "value": len(enq)}, {"name": "Converted", "value": sum(e.status == "converted" for e in enq)}],
        "latency": [{"name": d, "value": round(sum(v) / len(v))} for d, v in sorted(latency.items())],
        "sources": pairs(usage), "top_questions": group_questions(msgs), "knowledge_gaps": group_questions(bad),
        "insights": [x for x in [
            f"Most-asked course: {courses.most_common(1)[0][0]}" if courses else None,
            f"Most-used language: {langs.most_common(1)[0][0]}" if langs else None,
            f"Busiest hour (IST): {hours.most_common(1)[0][0]}:00" if hours else None,
            f"Most enquiries: {enquiry_courses.most_common(1)[0][0]}" if enq else None,
            f"Most negative feedback: {negative.most_common(1)[0][0]}" if negative else None,
        ] if x],
    }


def safe_cell(v):
    """Stops spreadsheet formula injection."""
    v = str(v)
    return "'" + v if v.startswith(("=", "+", "-", "@", "\t", "\r")) else v


@router.get("/enquiries.xlsx")
def export_xlsx(user=Depends(write), s=Depends(security.get_db)):
    import openpyxl
    data = enquiries(user, s)
    wb = openpyxl.Workbook()
    if data:
        wb.active.append(list(data[0]))
        for row in data:
            wb.active.append([str(safe_cell(v)) if v is not None else "" for v in row.values()])
    out = io.BytesIO()
    wb.save(out)
    audit(s, user, "xlsx_export", "enquiries")
    s.commit()
    return Response(out.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": 'attachment; filename="enquiries.xlsx"'})


class LLMSettings(BaseModel):
    model: str = Field(pattern=r"^[\w.:/-]{1,80}$")
    temperature: float = Field(ge=0, le=1)
    num_predict: int = Field(ge=50, le=600)
    num_ctx: int = Field(ge=1024, le=8192)
    embed_model: str | None = Field(default=None, pattern=r"^[\w.:/-]{1,80}$")
    timeout: int | None = Field(default=None, ge=15, le=600)


@router.get("/llm")
def get_llm(user=Depends(manage), s=Depends(security.get_db)):
    return rag.llm_settings(s)


@router.put("/llm")
def put_llm(body: LLMSettings, user=Depends(manage), s=Depends(security.get_db)):
    previous = rag.llm_settings(s)["embed_model"]
    for key, value in body.model_dump(exclude_none=True).items():
        s.merge(db.Setting(key=f"llm.{key}", value=str(value)))
    audit(s, user, "llm_settings", body.model)
    s.commit()
    out = rag.llm_settings(s)
    if out["embed_model"] != previous:
        out["index"] = rag.reindex(s, "embedding model changed")
    return out


@router.post("/llm/test")
def test_llm(user=Depends(manage), s=Depends(security.get_db)):
    model = rag.llm_settings(s)["model"]
    try:  # the server address comes only from .env, so the panel cannot point it elsewhere
        r = httpx.get(f"{config.OLLAMA_URL}/api/tags", timeout=5)
        r.raise_for_status()
        names = [m["name"] for m in r.json().get("models", [])]
    except Exception:
        return {"message": "Ollama is not reachable. Start Ollama and try again."}
    found = model in names or f"{model}:latest" in names
    if not found:
        return {"message": f"Connected, but '{model}' is NOT installed. Installed: {', '.join(names) or 'none'}"}
    results = []
    try:  # a real request to each model, so the message reports what actually works
        start = time.perf_counter()
        llm = rag.llm_settings(s)
        r = httpx.post(f"{config.OLLAMA_URL}/api/generate", timeout=llm["timeout"],
                       json={"model": model, "prompt": "Say OK.", "stream": False, "options": {"num_predict": 8}})
        r.raise_for_status()
        results.append(f"'{model}' is installed and answered in {time.perf_counter() - start:.1f}s")
    except Exception as exc:
        results.append(f"'{model}' is installed but did not answer ({type(exc).__name__})")
    try:
        results.append(f"embedding model returned {len(rag.embed(['test'], 'query')[0])} dimensions")
    except Exception:
        results.append("the embedding model did not answer")
    return {"message": "Connected. " + "; ".join(results) + "."}


@router.get("/health")
def health(user=Depends(manage), s=Depends(security.get_db)):
    def counts(column):
        return {str(k): v for k, v in s.execute(select(column, func.count()).group_by(column)).all()}
    try:
        httpx.get(f"{config.OLLAMA_URL}/api/tags", timeout=2).raise_for_status()
        ollama = "reachable"
    except Exception:
        ollama = "not reachable"
    crawl = s.get(db.Setting, "crawl.last")
    log_file = config.DATA_DIR / "errors.log"
    return {"ollama": ollama, "lead_status": counts(db.Enquiry.status), "request_types": counts(db.EnquiryDetail.request_type),
            "documents": counts(db.Document.status), "webhooks": counts(db.WebhookEvent.state),
            "last_crawl": json.loads(crawl.value) if crawl else "no crawl recorded",
            "recent_errors": log_file.read_text(encoding="utf-8", errors="replace").splitlines()[-20:] if log_file.exists() else []}


@router.get("/export.csv")
def export(what: str = "messages", days: int = 30, start: str = "", end: str = "", user=Depends(write), s=Depends(security.get_db)):
    if what == "enquiries":
        data = enquiries(user, s)
    elif what == "weekly":
        summary = analytics(7, "", "", "", "", "", user, s)
        data = [{"metric": k, "value": v} for k, v in summary["totals"].items()]
    else:
        data = [msg_json(*r) for r in filtered(s, days, start, end)]
    out = io.StringIO()
    if data:
        w = csv.DictWriter(out, fieldnames=list(data[0]))
        w.writeheader()
        w.writerows({k: safe_cell(v) for k, v in row.items()} for row in data)
    audit(s, user, "csv_export", what)
    s.commit()
    return Response("\ufeff" + out.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{"enquiries" if what == "enquiries" else "weekly" if what == "weekly" else "questions"}.csv"'})


# ---------- users and audit ----------
class NewUser(BaseModel):
    username: str = Field(pattern=r"^[A-Za-z0-9_.-]{3,64}$")
    password: str = Field(max_length=200)
    role: str = Field(pattern="^(admin|editor|viewer)$")


@router.post("/users")
def create_user(body: NewUser, user=Depends(manage), s=Depends(security.get_db)):
    try:
        security.check_password_rules(body.password)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    if s.query(db.AdminUser).filter_by(username=body.username).first():
        raise HTTPException(409, "Username exists")
    s.add(db.AdminUser(username=body.username, password_hash=security.hasher.hash(body.password), role=body.role))
    audit(s, user, "user_created", f"{body.username} ({body.role})")
    s.commit()
    return {"ok": True}


class RoleChange(BaseModel):
    role: str = Field(pattern="^(admin|editor|viewer)$")
    active: bool = True


@router.get("/users")
def users(user=Depends(manage), s=Depends(security.get_db)):
    return [{"id": u.id, "username": u.username, "role": u.role, "active": u.active} for u in s.scalars(select(db.AdminUser))]


@router.put("/users/{user_id}")
def change_user(user_id: int, body: RoleChange, user=Depends(manage), s=Depends(security.get_db)):
    target = s.get(db.AdminUser, user_id)
    if not target:
        raise HTTPException(404)
    if target.id == user.id:
        raise HTTPException(400, "You cannot change your own role")
    target.role, target.active = body.role, body.active
    s.query(db.AdminSession).filter_by(user_id=target.id).delete()
    audit(s, user, "role_changed", f"{target.username} -> {body.role}, active={body.active}")
    s.commit()
    return {"ok": True}


@router.get("/audit")
def audit_log(user=Depends(manage), s=Depends(security.get_db)):
    return [{"user": a.user, "action": a.action, "detail": a.detail, "time": a.created_at.isoformat() + "Z"}
            for a in s.scalars(select(db.AuditLog).order_by(db.AuditLog.id.desc()).limit(300))]
