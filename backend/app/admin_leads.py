"""Lead management, counselling / callback / human-support requests and conversations."""
import csv
import io
from datetime import datetime, timedelta

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select

from . import db, notify, security
from .admin import audit, safe_cell

router = APIRouter(prefix="/api/admin")
read, write = security.require("read"), security.require("write")
SORTS = {"created": db.Enquiry.id, "name": func.lower(db.Enquiry.name), "status": db.Enquiry.status,
         "course": db.Enquiry.course, "follow_up": db.EnquiryDetail.follow_up}


def today_ist():
    return (db.now() + timedelta(minutes=330)).date().isoformat()


class Filters(BaseModel):
    q: str = ""
    status: str = ""
    request_type: str = ""
    state: str = ""
    course: str = ""
    start: str = ""
    end: str = ""
    follow_up: str = ""
    sort: str = "created"
    order: str = "desc"


def query(f: Filters):
    stmt = (select(db.Enquiry, db.EnquiryDetail, db.RequestState)
            .outerjoin(db.EnquiryDetail, db.EnquiryDetail.enquiry_id == db.Enquiry.id)
            .outerjoin(db.RequestState, db.RequestState.enquiry_id == db.Enquiry.id))
    if f.q:
        stmt = stmt.where(or_(*(c.contains(f.q, autoescape=True)
                                for c in (db.Enquiry.name, db.Enquiry.phone, db.Enquiry.email, db.EnquiryDetail.message))))
    if f.status:
        stmt = stmt.where(db.Enquiry.status == f.status)
    if f.request_type:
        stmt = stmt.where(db.EnquiryDetail.request_type.in_(f.request_type.split(",")))
    if f.course:
        stmt = stmt.where(db.Enquiry.course == f.course)
    if f.state == "pending":  # requests saved before this feature have no state row
        stmt = stmt.where(or_(db.RequestState.state.is_(None), db.RequestState.state != "completed"))
    elif f.state:
        stmt = stmt.where(db.RequestState.state == f.state)
    try:  # dates are chosen in Indian time
        if f.start:
            stmt = stmt.where(db.Enquiry.created_at >= datetime.fromisoformat(f.start) - timedelta(minutes=330))
        if f.end:
            stmt = stmt.where(db.Enquiry.created_at < datetime.fromisoformat(f.end) + timedelta(days=1, minutes=-330))
    except ValueError:
        raise HTTPException(422, "Dates must be YYYY-MM-DD")
    if f.follow_up == "due":
        stmt = stmt.where(db.EnquiryDetail.follow_up != "", db.EnquiryDetail.follow_up <= today_ist(),
                          db.Enquiry.status.not_in(("converted", "not_interested", "closed", "resolved")))
    elif f.follow_up == "scheduled":
        stmt = stmt.where(db.EnquiryDetail.follow_up != "")
    column = SORTS.get(f.sort, db.Enquiry.id)
    return stmt.order_by(column.asc() if f.order == "asc" else column.desc(), db.Enquiry.id.desc())


def row_json(e, x, r):
    cols = ("id", "name", "phone", "email", "course", "branch", "contact_time", "status")
    extra = ("request_type", "education", "profession", "message", "follow_up", "notes", "conversation_id", "consent_text")
    return {**{c: getattr(e, c) for c in cols}, **{c: getattr(x, c) if x else "" for c in extra},
            "training": r.training if r else "", "request_state": r.state if r else "pending",
            "completed_at": r.completed_at.isoformat() + "Z" if r and r.completed_at else "",
            "time": e.created_at.isoformat() + "Z", "consent_at": e.consent_at.isoformat() + "Z"}


@router.get("/leads")
def leads(f: Filters = Depends(), page: int = 1, size: int = 25, user=Depends(write), s=Depends(security.get_db)):
    size, page = max(1, min(size, 100)), max(1, page)
    stmt = query(f)
    total = s.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    rows = s.execute(stmt.limit(size).offset((page - 1) * size)).all()
    return {"items": [row_json(*r) for r in rows], "total": total, "page": page, "size": size}


def export_rows(s, f):
    return [row_json(*r) for r in s.execute(query(f)).all()]


@router.get("/leads.csv")
def leads_csv(f: Filters = Depends(), user=Depends(write), s=Depends(security.get_db)):
    rows, out = export_rows(s, f), io.StringIO()
    if rows:
        w = csv.DictWriter(out, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows({k: safe_cell(v) for k, v in r.items()} for r in rows)
    audit(s, user, "csv_export", f"leads ({len(rows)})")
    s.commit()
    return Response("\ufeff" + out.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="leads.csv"'})


@router.get("/leads.xlsx")
def leads_xlsx(f: Filters = Depends(), user=Depends(write), s=Depends(security.get_db)):
    import openpyxl
    rows, wb, out = export_rows(s, f), openpyxl.Workbook(), io.BytesIO()
    if rows:
        wb.active.append(list(rows[0]))
        for r in rows:
            wb.active.append([str(safe_cell(v)) if v is not None else "" for v in r.values()])
    wb.save(out)
    audit(s, user, "xlsx_export", f"leads ({len(rows)})")
    s.commit()
    return Response(out.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": 'attachment; filename="leads.xlsx"'})


def get_lead(s, lead_id):
    e = s.get(db.Enquiry, lead_id)
    if not e:
        raise HTTPException(404)
    return e


def transcript(s, conversation_id):
    return [{"question": m.question, "answer": m.answer, "status": m.status, "time": m.created_at.isoformat() + "Z"}
            for m in s.scalars(select(db.Message).where(db.Message.conversation_id == conversation_id).order_by(db.Message.id))]


@router.get("/leads/{lead_id}")
def lead(lead_id: int, user=Depends(write), s=Depends(security.get_db)):
    e = get_lead(s, lead_id)
    x, r = s.get(db.EnquiryDetail, lead_id), s.get(db.RequestState, lead_id)
    history = s.scalars(select(db.RequestEvent).where(db.RequestEvent.enquiry_id == lead_id).order_by(db.RequestEvent.id.desc()))
    consents = s.scalars(select(db.ConsentLog).where(db.ConsentLog.enquiry_id == lead_id).order_by(db.ConsentLog.id))
    others = s.scalars(select(db.Enquiry).where(db.Enquiry.phone == e.phone, db.Enquiry.id != lead_id))
    return {**row_json(e, x, r),
            "history": [{"kind": h.kind, "text": h.text, "user": h.user, "time": h.created_at.isoformat() + "Z"} for h in history],
            "consents": [{"version": c.version, "text": c.text, "time": c.created_at.isoformat() + "Z"} for c in consents],
            "other_requests": [{"id": o.id, "status": o.status, "time": o.created_at.isoformat() + "Z"} for o in others],
            "conversation": transcript(s, x.conversation_id) if x and x.conversation_id else []}


class Activity(BaseModel):
    kind: str = Field(default="note", pattern="^(note|call|counselling|callback|support)$")
    text: str = Field(default="", max_length=1000)
    follow_up: str | None = Field(default=None, pattern=r"^($|\d{4}-\d{2}-\d{2})$")
    state: str | None = Field(default=None, pattern="^(pending|in_progress|completed)$")


@router.post("/leads/{lead_id}/activity")
def activity(lead_id: int, body: Activity, tasks: BackgroundTasks, user=Depends(write), s=Depends(security.get_db)):
    get_lead(s, lead_id)
    changes = [body.text.strip()] if body.text.strip() else []
    if body.follow_up is not None:
        x = s.get(db.EnquiryDetail, lead_id) or db.EnquiryDetail(enquiry_id=lead_id, notes="")
        if (x.follow_up or "") != body.follow_up:
            x.follow_up = body.follow_up
            s.add(x)
            changes.append(f"Follow-up: {body.follow_up or 'cleared'}")
    if body.state:
        r = s.get(db.RequestState, lead_id) or db.RequestState(enquiry_id=lead_id, state="pending")
        if r.state != body.state:
            r.state, r.completed_at = body.state, db.now() if body.state == "completed" else None
            s.add(r)
            changes.append(f"Request marked {body.state.replace('_', ' ')}")
    if not changes:
        raise HTTPException(422, "Nothing to save")
    s.add(db.RequestEvent(enquiry_id=lead_id, kind=body.kind, text=". ".join(changes), user=user.username))
    audit(s, user, "lead_activity", f"#{lead_id} {body.kind}")
    notify.enqueue(s, "lead.updated", lead_id, "updated", str(int(db.now().timestamp() * 1000)))
    s.commit()
    tasks.add_task(notify.deliver_due)
    return {"ok": True}


@router.get("/notifications")
def notifications(user=Depends(write), s=Depends(security.get_db)):
    rows = s.execute(select(db.EnquiryDetail.request_type, func.count()).join(db.Enquiry, db.Enquiry.id == db.EnquiryDetail.enquiry_id)
                     .where(db.Enquiry.status == "new").group_by(db.EnquiryDetail.request_type)).all()
    return {"new": {k: v for k, v in rows}, "latest_id": s.scalar(select(func.max(db.Enquiry.id))) or 0}


@router.get("/conversations")
def conversations(q: str = "", page: int = 1, user=Depends(read), s=Depends(security.get_db)):
    size, page = 25, max(1, page)
    stmt = select(db.Message.conversation_id, func.count(), func.min(db.Message.created_at), func.max(db.Message.id))
    if q:
        stmt = stmt.where(db.Message.conversation_id.in_(
            select(db.Message.conversation_id).where(db.Message.question.contains(q, autoescape=True))))
    stmt = stmt.group_by(db.Message.conversation_id)
    total = s.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = s.execute(stmt.order_by(func.max(db.Message.id).desc()).limit(size).offset((page - 1) * size)).all()
    last = {m.id: m for m in s.scalars(select(db.Message).where(db.Message.id.in_([r[3] for r in rows])))}
    return {"total": total, "page": page, "size": size,
            "items": [{"id": c, "messages": n, "started": start.isoformat() + "Z", "last_question": last[top].question,
                       "language": last[top].language} for c, n, start, top in rows]}


@router.get("/conversations/{conversation_id}")
def conversation(conversation_id: int, user=Depends(read), s=Depends(security.get_db)):
    if not s.get(db.Conversation, conversation_id):
        raise HTTPException(404)
    return {"id": conversation_id, "messages": transcript(s, conversation_id)}
