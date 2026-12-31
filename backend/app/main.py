import json
import logging
import threading
from logging.handlers import RotatingFileHandler
import re
import secrets
import time
from contextlib import asynccontextmanager

from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select, text as sql

from . import admin, admin_leads, admin_ops, chat, competitors, config, db, jobs, notify, rag, security, seed

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("midm")


def initialise():
    db.Base.metadata.create_all(db.engine)
    with db.SessionLocal() as s:
        for name, permissions in db.ROLES.items():
            s.merge(db.Role(name=name, permissions=permissions))
        if not s.scalar(select(db.Document.id).limit(1)):
            for c in seed.COURSES:
                s.merge(db.Course(**c, collected_on=seed.COLLECTED))
                text = f"{c['name']} course. {c['purpose']}. Topics: {', '.join(c['topics'])}."
                rag.set_content(s, db.Document(kind="page", title=f"{c['name']} course", url=c["url"], status="website"), text)
            for key, (title, url, texts) in seed.ANSWERS.items():
                rag.set_content(s, db.Document(kind="page", title=title, url=url, status="website"), texts["en"])
            s.commit()
            rag.reindex(s, "initial seed")
        s.commit()


@asynccontextmanager
async def lifespan(_):
    initialise()
    handler = RotatingFileHandler(config.DATA_DIR / "errors.log", maxBytes=200_000, backupCount=1, encoding="utf-8")
    handler.setLevel(logging.WARNING)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))  # message only, no tracebacks
    handler.format = lambda r, f=handler.formatter: f"{f.formatTime(r)} {r.levelname} {r.getMessage()}"
    log.addHandler(handler)
    stop = threading.Event()
    threading.Thread(target=jobs.worker, args=(stop,), daemon=True).start()
    yield
    stop.set()
    log.removeHandler(handler)
    handler.close()


app = FastAPI(title="MIDM Assistant", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
for module in (admin, admin_leads, admin_ops, competitors):
    app.include_router(module.router)
if config.ALLOWED_HOSTS:
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=config.ALLOWED_HOSTS)


@app.middleware("http")
async def headers(request: Request, call_next):
    length = request.headers.get("content-length", "0")
    if not length.isdigit() or int(length) > (config.MAX_UPLOAD_MB + 1) * 1024 * 1024:
        return JSONResponse({"detail": "Request too large"}, 413)
    if "transfer-encoding" in request.headers:  # a chunked body would skip the size limit
        return JSONResponse({"detail": "Content-Length required"}, 411)
    response = await call_next(request)
    is_admin = request.url.path.startswith(("/admin", "/api/admin"))
    ancestors = "'none'" if is_admin else config.FRAME_ANCESTORS
    response.headers["Content-Security-Policy"] = ("default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
                                                   f"object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors {ancestors}")
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if is_admin:
        response.headers["X-Frame-Options"] = "DENY"
    if config.COOKIE_SECURE:
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(Exception)
async def unhandled(_, exc):
    log.error("unhandled %s", type(exc).__name__, exc_info=exc)
    return JSONResponse({"detail": "Something went wrong. Please try again."}, 500)


def visitor(x_session: str = Header(default=""), s=Depends(security.get_db)):
    row = s.query(db.VisitorSession).filter_by(token_hash=security.token_hash(x_session)).first() if x_session else None
    if not row:
        raise HTTPException(401, "Session expired")
    return row


@app.get("/api/health")
def health(s=Depends(security.get_db)):
    s.execute(sql("SELECT 1"))
    return {"ok": True}


@app.post("/api/session")
def new_session(request: Request, s=Depends(security.get_db)):
    security.rate_limit(f"session:{security.client_ip(request)}", 30)
    token = secrets.token_urlsafe(32)
    s.add(db.VisitorSession(token_hash=security.token_hash(token)))
    s.commit()
    return {"token": token, "suggestions": chat.suggestions("en", "", "")}


class Ask(BaseModel):
    message: str = Field(min_length=1, max_length=500)
    language: str = Field(default="", pattern="^(|en|hi|mr)$")
    mode: str = Field(default="quick", pattern="^(quick|thinking)$")


def redact(text):
    """Keep phone numbers and emails out of stored questions."""
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "[email]", text)
    return re.sub(r"(?<!\d)(\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)", "[phone]", text)


def current_conversation(s, v):
    conv = s.scalar(select(db.Conversation).where(db.Conversation.session_id == v.id, db.Conversation.status == "open")
                    .order_by(db.Conversation.id.desc()))
    if not conv:
        conv = db.Conversation(session_id=v.id, state={})
        s.add(conv)
        s.flush()
    return conv


@app.post("/api/chat")
def ask(body: Ask, request: Request, v=Depends(visitor), s=Depends(security.get_db)):
    """Server-sent events: {token} while generating, then one {done} object."""
    security.rate_limit(f"chat:{security.client_ip(request)}", 30)
    start = time.perf_counter()
    question = body.message.strip()
    conv = current_conversation(s, v)
    state = dict(conv.state or {})
    state["mode"] = body.mode
    past = s.execute(select(db.Message.question, db.Message.answer).where(db.Message.conversation_id == conv.id)
                     .order_by(db.Message.id.desc()).limit(3)).all()
    out = chat.answer(s, state, question, body.language, [tuple(r) for r in reversed(past)])
    conv.state = state
    s.commit()
    conv_id = conv.id

    def events():
        if "stream" in out:
            parts = []
            try:
                def raw():
                    for piece in rag.generate(*out["stream"]):
                        parts.append(piece)
                        yield piece

                for piece in rag.guarded(raw(), out["stream"][1]):
                    yield f"data: {json.dumps({'token': piece})}\n\n"
                chat.finish_llm(out, "".join(parts))
            except rag.Ungrounded:
                chat.reject_ungrounded(out)
            except Exception as exc:
                log.warning("LLM unavailable: %s", type(exc).__name__)
                out.update(answer=chat.fallback(out["language"]), status="unanswered", sources=[], confidence=0.0)
        out.pop("stream", None)
        with db.SessionLocal() as s2:
            m = db.Message(conversation_id=conv_id, question=redact(question), answer=out["answer"], intent=out["intent"],
                           language=out["language"], course=out["course"], sources=out["sources"], confidence=out["confidence"],
                           status=out["status"], response_ms=int((time.perf_counter() - start) * 1000))
            s2.add(m)
            s2.commit()
            payload = {**out, "id": m.id}
        yield f"data: {json.dumps({'done': payload})}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream")


@app.post("/api/clear")
def clear(v=Depends(visitor), s=Depends(security.get_db)):
    current_conversation(s, v).status = "closed"
    s.commit()
    return {"ok": True}


class Rating(BaseModel):
    message_id: int
    helpful: bool
    comment: str = Field(default="", max_length=500)


@app.post("/api/feedback")
def feedback(body: Rating, request: Request, v=Depends(visitor), s=Depends(security.get_db)):
    security.rate_limit(f"feedback:{security.client_ip(request)}", 30)
    owner = s.scalar(select(db.Conversation.session_id).join(db.Message, db.Message.conversation_id == db.Conversation.id)
                     .where(db.Message.id == body.message_id))
    if owner != v.id:
        raise HTTPException(404)
    row = s.query(db.Feedback).filter_by(message_id=body.message_id).first() or db.Feedback(message_id=body.message_id)
    row.helpful, row.comment = body.helpful, redact(body.comment)
    s.add(row)
    s.commit()
    return {"ok": True}


@app.post("/api/event/enquiry-opened")
def enquiry_opened(request: Request, v=Depends(visitor), s=Depends(security.get_db)):
    security.rate_limit(f"event:{security.client_ip(request)}", 20)
    s.add(db.AnalyticsEvent(name="enquiry_form_opened"))
    s.commit()
    return {"ok": True}


class Lead(BaseModel):
    model_config = {"str_strip_whitespace": True}

    @field_validator("phone")
    @classmethod
    def real_number(cls, value):
        if not 10 <= len(re.sub(r"\D", "", value)) <= 13:
            raise ValueError("Enter a phone number with at least 10 digits")
        return value

    name: str = Field(min_length=2, max_length=100)
    phone: str = Field(pattern=r"^\+?[0-9 -]{10,15}$")
    email: str = Field(default="", max_length=120, pattern=r"^($|[^@\s]+@[^@\s]+\.[^@\s]+)$")
    course: str = Field(default="", pattern="^(|digital-marketing|seo|google-ppc|web-analytics|social-media|performance)$")
    branch: str = Field(default="", max_length=60)
    contact_time: str = Field(default="", max_length=60)
    consent: bool
    request_type: str = Field(default="counselling", pattern="^(counselling|callback|course_info|admission|human_support|general)$")
    education: str = Field(default="", max_length=100)
    profession: str = Field(default="", max_length=100)
    message: str = Field(default="", max_length=500)
    training: str = Field(default="", max_length=200)


CONSENT_VERSION = "v1"
CONSENT_TEXT = "v1: agreed that MIDM may use these details to contact me about this request."


def phone_key(phone):
    """The last ten digits, so +91 98765 43210 and 9876543210 are the same person."""
    return re.sub(r"\D", "", phone)[-10:]


@app.post("/api/enquiry")
def enquiry(body: Lead, request: Request, tasks: BackgroundTasks, v=Depends(visitor), s=Depends(security.get_db)):
    security.rate_limit(f"lead:{security.client_ip(request)}", 5, 600)
    if not body.consent:
        raise HTTPException(422, "Consent is required")
    extra = body.model_dump(include={"request_type", "education", "profession", "message"})
    # a repeat of a request nobody has handled yet is not stored twice
    waiting = s.execute(select(db.Enquiry.id, db.Enquiry.phone).join(db.EnquiryDetail, db.EnquiryDetail.enquiry_id == db.Enquiry.id)
                        .where(db.Enquiry.course == body.course, db.Enquiry.status == "new",
                               db.EnquiryDetail.request_type == body.request_type)).all()
    repeat = next((i for i, phone in waiting if phone_key(phone) == phone_key(body.phone)), None)
    if repeat:
        s.add(db.ConsentLog(enquiry_id=repeat, version=CONSENT_VERSION, text=CONSENT_TEXT))
        s.add(db.RequestEvent(enquiry_id=repeat, kind="note", user="visitor",
                              text="Submitted again" + (f": {redact(body.message)}" if body.message else "")))
        s.commit()
        return {"ok": True, "duplicate": True}
    e = db.Enquiry(**body.model_dump(exclude={"consent", "training", *extra}))
    s.add(e)
    s.flush()
    s.merge(db.EnquiryDetail(enquiry_id=e.id, conversation_id=current_conversation(s, v).id, notes="", follow_up="",
                             consent_text=CONSENT_TEXT, **extra))
    s.merge(db.RequestState(enquiry_id=e.id, state="pending", training=body.training))
    s.add(db.ConsentLog(enquiry_id=e.id, version=CONSENT_VERSION, text=CONSENT_TEXT))
    kind = {"human_support": "support.requested", "callback": "callback.requested",
            "counselling": "counselling.requested"}.get(body.request_type, "enquiry.created")
    notify.enqueue(s, kind, e.id)
    reference = secrets.token_hex(8)
    s.merge(db.RequestRef(enquiry_id=e.id, token_hash=security.token_hash(reference)))
    s.commit()
    tasks.add_task(notify.deliver_due)
    tasks.add_task(notify.email_admin, f"MIDM: new {body.request_type.replace('_', ' ')} request #{e.id}")
    return {"ok": True, "reference": reference}


class Reference(BaseModel):
    reference: str = Field(pattern="^[0-9a-f]{16}$")


@app.post("/api/request-status")
def request_status(body: Reference, request: Request, s=Depends(security.get_db)):
    security.rate_limit(f"status:{security.client_ip(request)}", 10, 600)
    ref = s.scalar(select(db.RequestRef).where(db.RequestRef.token_hash == security.token_hash(body.reference)))
    e = ref and s.get(db.Enquiry, ref.enquiry_id)
    if not e:
        raise HTTPException(404, "Not found")
    label = {"new": "Received", "resolved": "Completed", "converted": "Completed", "closed": "Closed",
             "not_interested": "Closed"}.get(e.status, "In progress")
    state = s.get(db.RequestState, e.id)
    if state and state.state == "completed":
        label = "Completed"
    elif state and state.state == "in_progress" and label == "Received":
        label = "In progress"
    return {"status": label}


DIST = config.BASE.parent / "frontend" / "dist"
if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/")
    def index():
        return FileResponse(DIST / "index.html")

    @app.get("/admin")
    def admin_page():
        return FileResponse(DIST / "admin.html")

    @app.get("/embed.js")
    def embed_js():
        return FileResponse(DIST / "embed.js", media_type="application/javascript")
