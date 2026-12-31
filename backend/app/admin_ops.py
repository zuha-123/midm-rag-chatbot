"""Crawler, webhooks, backup, retention, errors, summary figures and password change."""
import csv
import io
import shutil
import sqlite3
import time
from collections import Counter
from datetime import timedelta

import httpx
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from . import backup, config, crawler, db, notify, rag, retention, security, vectors
from .admin import audit, parse_range, safe_cell

router = APIRouter(prefix="/api/admin")
read, write, manage = security.require("read"), security.require("write"), security.require("users")


# ---------- crawler ----------
def run_json(r):
    result = r.result or {}
    return {"id": r.id, "site": r.site, "trigger": r.trigger, "status": r.status,
            "started": r.started_at.isoformat() + "Z", "finished": r.finished_at.isoformat() + "Z" if r.finished_at else "",
            "counts": {k: len(v) for k, v in result.items() if isinstance(v, list)}, "details": result}


@router.get("/crawler")
def crawler_status(user=Depends(read), s=Depends(security.get_db)):
    runs = s.scalars(select(db.CrawlRun).order_by(db.CrawlRun.id.desc()).limit(20))
    return {"sites": crawler.SITES, "running": crawler.lock.locked(),
            "site": crawler.SITES[0],
            "interval_hours": int(crawler.setting(s, "crawl.interval_hours", "0")), "runs": [run_json(r) for r in runs]}


class Crawl(BaseModel):
    site: str = Field(max_length=200)


@router.post("/crawler/run")
def crawl_now(body: Crawl, tasks: BackgroundTasks, user=Depends(write), s=Depends(security.get_db)):
    if body.site not in crawler.SITES:
        raise HTTPException(422, "Only the MIDM websites can be crawled")
    if crawler.lock.locked():
        raise HTTPException(409, "A crawl is already running")
    audit(s, user, "crawl_started", body.site)
    s.commit()
    tasks.add_task(crawler.run, body.site)
    return {"ok": True}


class Schedule(BaseModel):
    site: str = Field(max_length=200)
    interval_hours: int = Field(ge=0, le=720)


@router.put("/crawler/schedule")
def schedule(body: Schedule, user=Depends(manage), s=Depends(security.get_db)):
    if body.site not in crawler.SITES:
        raise HTTPException(422, "Only the MIDM websites can be crawled")
    s.merge(db.Setting(key="crawl.site", value=body.site))
    s.merge(db.Setting(key="crawl.interval_hours", value=str(body.interval_hours)))
    audit(s, user, "crawl_schedule", f"{body.site} every {body.interval_hours}h")
    s.commit()
    return {"ok": True}


# ---------- webhooks ----------
@router.get("/webhooks")
def webhooks(state: str = "", user=Depends(manage), s=Depends(security.get_db)):
    stmt = select(db.WebhookEvent).order_by(db.WebhookEvent.next_try.desc()).limit(200)
    if state:
        stmt = stmt.where(db.WebhookEvent.state == state)
    u = httpx.URL(config.WEBHOOK_URL) if config.WEBHOOK_URL else None
    return {"configured": bool(u) and len(config.WEBHOOK_SECRET) >= 32,
            "target": f"{u.scheme}://{u.host}" if u else "",  # the path can hold a secret
            "events": [{"event_id": e.event_id, "event": e.event, "enquiry_id": e.enquiry_id, "state": e.state,
                        "attempts": e.attempts, "last_error": e.last_error, "next_try": e.next_try.isoformat() + "Z"}
                       for e in s.scalars(stmt)]}


@router.post("/webhooks/test")
def webhook_test(user=Depends(manage), s=Depends(security.get_db)):
    if not config.WEBHOOK_URL or len(config.WEBHOOK_SECRET) < 32:
        raise HTTPException(400, "Set WEBHOOK_URL and a WEBHOOK_SECRET of 32+ characters in .env first")
    notify.enqueue(s, "test.ping", 0, "test", str(int(time.time() * 1000)))
    audit(s, user, "webhook_test")
    s.commit()
    notify.deliver_due()
    e = s.scalar(select(db.WebhookEvent).where(db.WebhookEvent.event == "test.ping").order_by(db.WebhookEvent.next_try.desc()))
    s.refresh(e)
    return {"state": e.state, "error": e.last_error}


class EventId(BaseModel):
    event_id: str = Field(max_length=100)


@router.post("/webhooks/retry")
def webhook_retry(body: EventId, tasks: BackgroundTasks, user=Depends(manage), s=Depends(security.get_db)):
    e = s.get(db.WebhookEvent, body.event_id)
    if not e:
        raise HTTPException(404)
    if e.state == "sent":
        raise HTTPException(409, "Already delivered")
    e.state, e.attempts, e.next_try = "pending", 0, db.now()
    audit(s, user, "webhook_retry", e.event_id)
    s.commit()
    tasks.add_task(notify.deliver_due)
    return {"ok": True}


# ---------- backup ----------
def _found(name):
    try:
        return backup.find(name)
    except ValueError as exc:
        raise HTTPException(404, str(exc))


@router.get("/backups")
def backups(user=Depends(manage)):
    return backup.listing()


@router.post("/backups")
def make_backup(user=Depends(manage), s=Depends(security.get_db)):
    try:
        out = backup.create()
    except (ValueError, sqlite3.Error) as exc:
        raise HTTPException(400, str(exc))
    audit(s, user, "backup_created", out.name)
    s.commit()
    return {"name": out.name}


@router.post("/backups/{name}/verify")
def verify_backup(name: str, user=Depends(manage)):
    """Test restore into a temporary database. The live database is not touched."""
    try:
        return {"ok": True, "rows": backup.verify(_found(name))}
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@router.get("/backups/{name}")
def download_backup(name: str, user=Depends(manage), s=Depends(security.get_db)):
    path = _found(name)
    audit(s, user, "backup_downloaded", name)
    s.commit()
    return FileResponse(path, filename=name, media_type="application/octet-stream")


# ---------- security and configuration ----------
@router.get("/config")
def configuration(user=Depends(manage), s=Depends(security.get_db)):
    """Shows whether things are set, never their secret values."""
    return {"secure_cookies": config.COOKIE_SECURE, "allowed_embedding_sites": config.FRAME_ANCESTORS,
            "allowed_hosts": config.ALLOWED_HOSTS or "any (set ALLOWED_HOSTS in production)",
            "webhook": bool(config.WEBHOOK_URL), "email_notifications": bool(config.SMTP_HOST and config.NOTIFY_EMAIL),
            "session_hours": config.SESSION_HOURS, "max_upload_mb": config.MAX_UPLOAD_MB,
            "ollama_is_local": httpx.URL(config.OLLAMA_URL).host in ("127.0.0.1", "localhost", "::1"),
            "retention": retention.settings(s)}


class Retention(BaseModel):
    chat_days: int = Field(ge=0, le=3650)
    closed_lead_days: int = Field(ge=0, le=3650)


@router.put("/retention")
def set_retention(body: Retention, user=Depends(manage), s=Depends(security.get_db)):
    for key, value in body.model_dump().items():
        if 0 < value < 30:
            raise HTTPException(422, "Use 0 (keep) or at least 30 days")
        s.merge(db.Setting(key=f"retention.{key}", value=str(value)))
    audit(s, user, "retention_settings", str(body.model_dump()))
    s.commit()
    return retention.apply(s, dry_run=True)


@router.post("/retention/run")
def run_retention(user=Depends(manage), s=Depends(security.get_db)):
    backup_name = backup.create().name if config.DATABASE_URL.startswith("sqlite") else ""
    audit(s, user, "retention_run", backup_name)
    s.commit()
    return {**retention.apply(s), "backup": backup_name}


class PasswordChange(BaseModel):
    current: str = Field(max_length=200)
    new: str = Field(max_length=200)


@router.post("/password")
def change_password(body: PasswordChange, user=Depends(read), s=Depends(security.get_db)):
    security.rate_limit(f"password:{user.id}", 5, 300)
    try:
        security.hasher.verify(user.password_hash, body.current)
    except Exception:
        raise HTTPException(403, "Current password is wrong")
    try:
        security.check_password_rules(body.new)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    row = s.get(db.AdminUser, user.id)
    row.password_hash = security.hasher.hash(body.new)
    s.query(db.AdminSession).filter_by(user_id=user.id).delete()  # sign out everywhere
    audit(s, user, "password_changed")
    s.commit()
    return {"ok": True}


# ---------- logs and summary ----------
@router.get("/errors")
def errors(user=Depends(manage)):
    path = config.DATA_DIR / "errors.log"
    return path.read_text(encoding="utf-8", errors="replace").splitlines()[-200:][::-1] if path.exists() else []


def ai_status(s):
    llm = rag.llm_settings(s)
    out = {"reachable": False, "generation_model": llm["model"], "generation_installed": False,
           "embedding_model": llm["embed_model"], "embedding_installed": False, "vectors": 0}
    try:
        r = httpx.get(f"{config.OLLAMA_URL}/api/tags", timeout=2)
        r.raise_for_status()
        names = {m["name"] for m in r.json().get("models", [])}
        out.update(reachable=True, installed=sorted(names),
                   generation_installed=bool({llm["model"], llm["model"] + ":latest"} & names),
                   embedding_installed=bool({llm["embed_model"], llm["embed_model"] + ":latest"} & names))
    except Exception:
        pass
    try:
        out["vectors"] = vectors.count() if config.USE_VECTORS else 0
    except Exception:
        out["vectors"] = "vector store unavailable"
    return out


@router.get("/ai-status")
def ai(user=Depends(read), s=Depends(security.get_db)):
    return {**ai_status(s), "disk_free_gb": round(shutil.disk_usage(config.DATA_DIR).free / 1e9, 1)}


def build_summary(s, days, start, end):
    a, b = parse_range(days, start, end)
    leads = s.scalars(select(db.Enquiry).where(db.Enquiry.created_at >= a, db.Enquiry.created_at < b)).all()
    ids = [e.id for e in leads]
    types = dict(s.execute(select(db.EnquiryDetail.request_type, func.count()).where(db.EnquiryDetail.enquiry_id.in_(ids))
                           .group_by(db.EnquiryDetail.request_type)).all())
    today = (db.now() + timedelta(minutes=330)).date().isoformat()
    due = s.scalar(select(func.count()).select_from(db.EnquiryDetail).join(db.Enquiry, db.Enquiry.id == db.EnquiryDetail.enquiry_id).where(
        db.EnquiryDetail.follow_up != "", db.EnquiryDetail.follow_up <= today,
        db.Enquiry.status.not_in(("converted", "not_interested", "closed", "resolved"))))
    trend = Counter((e.created_at + timedelta(minutes=330)).date().isoformat() for e in leads)
    crawl = s.scalar(select(db.CrawlRun).order_by(db.CrawlRun.id.desc()).limit(1))
    log_file = config.DATA_DIR / "errors.log"
    conversations = s.scalar(select(func.count(func.distinct(db.Message.conversation_id)))
                             .where(db.Message.created_at >= a, db.Message.created_at < b))
    return {"totals": {"total_enquiries": len(leads), "new_leads": sum(e.status == "new" for e in leads),
                       "converted": sum(e.status == "converted" for e in leads), "pending_follow_ups": due,
                       "counselling_requests": types.get("counselling", 0), "callback_requests": types.get("callback", 0),
                       "support_requests": types.get("human_support", 0), "conversations": conversations},
            "status": dict(Counter(e.status for e in leads)),
            "course_interest": dict(Counter(e.course or "not specified" for e in leads)),
            "lead_trend": [{"name": k, "value": v} for k, v in sorted(trend.items())],
            "last_crawl": {"site": crawl.site, "status": crawl.status, "started": crawl.started_at.isoformat() + "Z"} if crawl else None,
            "errors_logged": len(log_file.read_text(encoding="utf-8", errors="replace").splitlines()) if log_file.exists() else 0}


@router.get("/summary")
def summary(days: int = 30, start: str = "", end: str = "", user=Depends(read), s=Depends(security.get_db)):
    return build_summary(s, days, start, end)


@router.get("/summary.csv")
def summary_csv(days: int = 30, start: str = "", end: str = "", user=Depends(write), s=Depends(security.get_db)):
    data, out = build_summary(s, days, start, end), io.StringIO()
    w = csv.writer(out)
    w.writerow(["section", "name", "value"])
    for section in ("totals", "status", "course_interest"):
        w.writerows([section, safe_cell(k), v] for k, v in data[section].items())
    w.writerows(["lead_trend", r["name"], r["value"]] for r in data["lead_trend"])
    audit(s, user, "csv_export", "summary report")
    s.commit()
    return Response("\ufeff" + out.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="report.csv"'})
