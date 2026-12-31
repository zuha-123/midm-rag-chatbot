"""Optional data retention. Off (0) until an admin chooses a period."""
from datetime import timedelta

from sqlalchemy import delete, select

from . import db

FINISHED = ("closed", "not_interested", "resolved")
CHILDREN = (db.EnquiryDetail, db.RequestRef, db.RequestState, db.RequestEvent, db.ConsentLog, db.WebhookEvent)


def delete_enquiries(s, ids):
    for model in CHILDREN:
        s.execute(delete(model).where(model.enquiry_id.in_(ids)))
    s.execute(delete(db.Enquiry).where(db.Enquiry.id.in_(ids)))


def settings(s):
    def value(key):
        row = s.get(db.Setting, f"retention.{key}")
        return int(row.value) if row else 0
    return {"chat_days": value("chat_days"), "closed_lead_days": value("closed_lead_days")}


def apply(s, dry_run=False):
    cfg, out = settings(s), {"visitor_sessions": 0, "enquiries": 0}
    if cfg["chat_days"]:
        ids = s.scalars(select(db.VisitorSession.id).where(
            db.VisitorSession.created_at < db.now() - timedelta(days=cfg["chat_days"]))).all()
        out["visitor_sessions"] = len(ids)
        if ids and not dry_run:
            s.execute(delete(db.VisitorSession).where(db.VisitorSession.id.in_(ids)))
    if cfg["closed_lead_days"]:
        cutoff = db.now() - timedelta(days=cfg["closed_lead_days"])
        active = select(db.RequestEvent.enquiry_id).where(db.RequestEvent.created_at >= cutoff)
        ids = s.scalars(select(db.Enquiry.id).where(
            db.Enquiry.status.in_(FINISHED), db.Enquiry.created_at < cutoff, db.Enquiry.id.not_in(active))).all()
        out["enquiries"] = len(ids)
        if ids and not dry_run:
            delete_enquiries(s, ids)
    if not dry_run and any(out.values()):
        s.add(db.AuditLog(user="system", action="retention", detail=str(out)))
        s.commit()
    return out
