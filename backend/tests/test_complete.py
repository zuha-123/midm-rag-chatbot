import io
import json
import subprocess
from datetime import timedelta

import openpyxl
import pytest
from sqlalchemy import select

from app import admin, backup, chat, competitors, config, crawler, db, files, notify, rag, retention, security
from test_app import PASSWORD, ask, client, login, make_pdf, session  # noqa: F401 (client is a fixture)


@pytest.fixture(autouse=True)
def no_rate_limit():
    security._hits.clear()


def visitor_lead(client, **data):
    body = {"name": "Lead Person", "phone": "9811100000", "consent": True, **data}
    security._hits.clear()
    r = client.post("/api/enquiry", json=body, headers=session(client))
    assert r.status_code == 200, r.text
    return r.json()


def office_file(tmp_path, ext, source_ext, content):
    office = files.find_office()
    if not office:
        pytest.skip("LibreOffice not installed")
    source = tmp_path / f"sample.{source_ext}"
    source.write_text(content, encoding="utf-8")
    subprocess.run([office, f"-env:UserInstallation={(tmp_path / 'profile').as_uri()}", "--headless",
                    "--convert-to", ext, "--outdir", str(tmp_path), str(source)], check=True, capture_output=True, timeout=90)
    return (tmp_path / f"sample.{ext}").read_bytes()


def test_every_file_format_through_the_api(client, tmp_path):
    import docx
    h = login(client)
    d = docx.Document()
    d.add_paragraph("Word document about the demo timetable format check.")
    word = io.BytesIO()
    d.save(word)
    wb = openpyxl.Workbook()
    wb.active.append(["xlsx format check row", 7])
    sheet = io.BytesIO()
    wb.save(sheet)
    samples = {
        "a.txt": b"Plain text format check content.", "b.csv": b"course,note\nseo,csv format check",
        "c.json": b'{"note": "json format check content"}', "d.docx": word.getvalue(), "e.xlsx": sheet.getvalue(),
        "f.pdf": make_pdf("PDF format check content."),
        "g.doc": office_file(tmp_path, "doc", "txt", "Old Word format check content."),
        "h.xls": office_file(tmp_path, "xls", "csv", "name,value\nold excel format check,3\n"),
    }
    for name, data in samples.items():
        r = client.post("/api/admin/upload", headers=h, files={"file": (name, data)})
        assert r.status_code == 200 and r.json()["status"] == "pending", (name, r.text)
        full = client.get(f"/api/admin/documents/{r.json()['id']}").json()
        assert "format check" in full["content"].lower(), (name, full["content"], full["note"])
        assert client.post("/api/admin/upload", headers=h, files={"file": (name, data)}).status_code == 409  # duplicate
    # an uploaded file can be edited
    doc = next(x for x in client.get("/api/admin/documents").json() if x["title"] == "a.txt")
    body = {"title": "a.txt", "content": "Edited text of an uploaded file.", "kind": "file"}
    assert client.put(f"/api/admin/documents/{doc['id']}", json=body, headers=h).status_code == 200
    for name, data in {"x.exe": b"MZ", "y.docx": b"not a zip", "z.xls": b"not ole"}.items():
        assert client.post("/api/admin/upload", headers=h, files={"file": (name, data)}).status_code == 415


def test_leads_search_filter_sort_page_export(client):
    for i in range(7):
        visitor_lead(client, name=f"Pager {i}", phone=f"98222000{i:02d}", request_type="callback",
                     training="weekend online", course="seo")
    login(client)
    r = client.get("/api/admin/leads?q=Pager&size=3&page=3&sort=name&order=asc").json()
    assert r["total"] == 7 and [x["name"] for x in r["items"]] == ["Pager 6"]
    assert r["items"][0]["training"] == "weekend online"
    assert client.get("/api/admin/leads?q=Pager&course=google-ppc").json()["total"] == 0
    assert client.get("/api/admin/leads?q=Pager&start=2000-01-01&end=2000-01-02").json()["total"] == 0
    assert client.get("/api/admin/leads?q=%25").json()["total"] == 0  # no wildcard injection
    assert client.get("/api/admin/leads?start=nonsense").status_code == 422
    assert client.get("/api/admin/leads.csv?q=Pager").text.count("Pager") == 7
    book = openpyxl.load_workbook(io.BytesIO(client.get("/api/admin/leads.xlsx?q=Pager").content))
    assert book.active.max_row == 8


def test_request_history_completion_and_student_status(client):
    ref = visitor_lead(client, name="Counsel Me", phone="9833300001", request_type="counselling")["reference"]
    again = visitor_lead(client, name="Counsel Me", phone="+91 98333 00001", request_type="counselling")
    assert again == {"ok": True, "duplicate": True}
    h = login(client)
    lead = client.get("/api/admin/leads?q=Counsel Me").json()["items"]
    assert len(lead) == 1
    url = f"/api/admin/leads/{lead[0]['id']}"
    assert client.post(url + "/activity", headers=h, json={"text": ""}).status_code == 422
    body = {"kind": "counselling", "text": "Spoke about SEO", "follow_up": "2020-01-01", "state": "in_progress"}
    assert client.post(url + "/activity", headers=h, json=body).status_code == 200
    assert client.get("/api/admin/leads?follow_up=due&q=Counsel Me").json()["total"] == 1
    detail = client.get(url).json()
    assert len(detail["consents"]) == 2 and any("Spoke about SEO" in x["text"] for x in detail["history"])
    assert client.post("/api/request-status", json={"reference": ref}).json()["status"] == "In progress"
    client.post(url + "/activity", headers=h, json={"state": "completed"})
    assert client.get(url).json()["completed_at"]
    assert client.get("/api/admin/leads?state=completed&q=Counsel Me").json()["total"] == 1
    assert client.post("/api/request-status", json={"reference": ref}).json()["status"] == "Completed"
    assert client.get("/api/admin/notifications").json()["latest_id"] >= lead[0]["id"]
    summary = client.get("/api/admin/summary?days=1").json()
    assert summary["totals"]["counselling_requests"] >= 1 and summary["lead_trend"]
    assert "total_enquiries" in client.get("/api/admin/summary.csv?days=1").text
    client.delete(f"/api/admin/enquiries/{lead[0]['id']}", headers=h)
    with db.SessionLocal() as s:
        for model in retention.CHILDREN:
            assert not s.scalars(select(model).where(model.enquiry_id == lead[0]["id"])).all()


def test_conversation_is_linked_and_listed(client):
    h = session(client)
    ask(client, h, "Can I attend a free demo?")
    client.post("/api/enquiry", headers=h, json={"name": "Linked One", "phone": "9844400001", "consent": True,
                                                  "request_type": "human_support"})
    login(client)
    lead = client.get("/api/admin/leads?q=Linked One").json()["items"][0]
    assert client.get(f"/api/admin/leads/{lead['id']}").json()["conversation"][0]["question"] == "Can I attend a free demo?"
    listed = client.get("/api/admin/conversations?q=free demo").json()
    assert listed["total"] >= 1
    assert client.get(f"/api/admin/conversations/{lead['conversation_id']}").json()["messages"]


def test_follow_up_keeps_topic(client):
    h = session(client)
    ask(client, h, "What are the batch timings?")
    assert ask(client, h, "and weekend?")["intent"] == "batch"


def test_streaming_never_shows_an_invented_number():
    class Chunk:
        content = "The course runs 2 months. Fee is 20,000. Write to midm@midm.co.in."
    results = [{"chunk": Chunk()}]
    assert "".join(rag.guarded(iter(["The fee ", "is ₹20,000 for ", "the course."]), results)) == "The fee is ₹20,000 for the course."
    shown = []
    with pytest.raises(rag.Ungrounded):
        for piece in rag.guarded(iter(["The fee for this ", "course is ₹", "45", ",000 only. ", "Join now."]), results):
            shown.append(piece)
    assert "45" not in "".join(shown)
    assert list(rag.guarded(iter(["NOT_", "FOUND"]), results)) == []
    assert rag.unsupported_numbers("Mail fake@example.com or see https://evil.test/x", results)
    assert not rag.unsupported_numbers("Mail midm@midm.co.in.", results)


def test_history_reaches_the_model(client, monkeypatch):
    h = login(client)
    d = client.post("/api/admin/documents", headers=h, json={"kind": "page", "title": "Alumni club",
                    "content": "The alumni club meets for networking evenings and mentoring circles."}).json()
    client.post(f"/api/admin/documents/{d['id']}/status", json={"status": "approved"}, headers=h)
    seen = []
    monkeypatch.setattr(rag, "generate", lambda *a: seen.append(a) or iter(["The alumni club offers mentoring circles."]))
    v = session(client)
    first = ask(client, v, "alumni club networking evenings")
    second = ask(client, v, "tell me more about that")
    assert first["status"] == second["status"] == "answered"
    assert seen[1][5][0][0] == "alumni club networking evenings"
    client.delete(f"/api/admin/documents/{d['id']}", headers=h)


PAGE = "<html><title>Workshop</title><body><main><h1>Workshop</h1><p>{}</p></main></body></html>"


def test_crawl_stores_pending_and_approval_replaces(client, monkeypatch):
    text = ["A workshop on campaign planning starts 3 January 2020 for learners."]
    monkeypatch.setattr(crawler, "sitemap_urls", lambda site: [])
    monkeypatch.setattr(crawler, "fetch_page", lambda url: (url + "workshop-test", PAGE.format(text[0])))
    run = lambda: crawler.run("https://midm-website-v3.vercel.app/", pause=0)

    def result(run_id):
        with db.SessionLocal() as s:
            return s.get(db.CrawlRun, run_id).result

    assert len(result(run())["new"]) == 1
    h = login(client)
    doc = next(x for x in client.get("/api/admin/documents").json() if x["title"] == "Workshop")
    assert doc["status"] == "pending" and "past dates" in doc["note"]
    with db.SessionLocal() as s:
        assert chat.answer(s, {}, "workshop on campaign planning")["status"] == "unanswered"
    assert len(result(run())["unchanged"]) == 1
    client.post(f"/api/admin/documents/{doc['id']}/status", json={"status": "approved"}, headers=h)
    text[0] = "A workshop on campaign planning with revised details for learners."
    assert len(result(run())["changed"]) == 1
    versions = [x for x in client.get("/api/admin/documents").json() if x["title"] == "Workshop"]
    newer = next(x for x in versions if x["status"] == "pending")
    client.post(f"/api/admin/documents/{newer['id']}/status", json={"status": "approved"}, headers=h)
    states = {x["id"]: x["status"] for x in client.get("/api/admin/documents").json() if x["title"] == "Workshop"}
    assert states == {doc["id"]: "historical", newer["id"]: "approved"}
    assert client.get("/api/admin/crawler").json()["runs"][0]["counts"]["changed"] == 1
    assert client.post("/api/admin/crawler/run", headers=h, json={"site": "https://evil.test/"}).status_code == 422
    assert client.put("/api/admin/crawler/schedule", headers=h,
                      json={"site": "https://midm-website-v3.vercel.app/", "interval_hours": 24}).status_code == 200


def test_competitors(client, monkeypatch):
    h = login(client)
    assert client.post("/api/admin/competitors", headers=h, json={"name": "Bad", "website": "http://x.com"}).status_code == 422
    c = client.post("/api/admin/competitors", headers=h, json={"name": "Local", "website": "https://127.0.0.1/"}).json()
    checked = client.post(f"/api/admin/competitors/{c['id']}/check", headers=h).json()
    assert checked["check_result"]["ok"] is False and "public" in checked["check_result"]["error"]
    for bad in ("https://10.0.0.5/", "https://169.254.169.254/latest", "https://[::1]/", "https://localhost/"):
        with pytest.raises(ValueError):
            competitors.fetch(bad)
    monkeypatch.setattr(competitors, "fetch", lambda url: (url, "<h2>SEO Course</h2><p>Fee ₹15,000 only</p>"))
    found = client.post(f"/api/admin/competitors/{c['id']}/check", headers=h).json()["check_result"]
    assert found["courses"] == ["SEO Course"] and "15,000" in found["prices"][0]
    url = f"/api/admin/competitors/{c['id']}/courses"
    assert client.post(url, headers=h, json={"name": "SEO", "verified": True}).status_code == 422  # no source
    client.post(url, headers=h, json={"name": "SEO", "midm_course": "seo", "price": "₹15,000", "source_url": "https://a.example/seo"})
    row = client.get("/api/admin/comparison").json()[0]
    assert row["competitor"] == "Local" and row["verified"] is False and row["midm_price"] == "not entered"
    assert client.delete(f"/api/admin/competitors/{c['id']}", headers=h).status_code == 200
    with db.SessionLocal() as s:
        assert not s.query(db.CompetitorCourse).count()


def test_backup_verify_download_and_restore(client, monkeypatch, tmp_path):
    h = login(client)
    name = client.post("/api/admin/backups", headers=h).json()["name"]
    assert client.post(f"/api/admin/backups/{name}/verify", headers=h).json()["rows"]["admin_users"] >= 2
    assert client.get(f"/api/admin/backups/{name}").content.startswith(b"SQLite format 3")
    assert client.get("/api/admin/backups/..%2Fmidm.db").status_code == 404
    with pytest.raises(ValueError):
        backup.find("../midm.db")
    broken = tmp_path / "broken.db"
    broken.write_bytes(b"not a database" * 100)
    with pytest.raises(ValueError):
        backup.verify(broken)
    # restore onto a separate test database, never the live one
    good = backup.find(name)
    monkeypatch.setattr(config, "DATABASE_URL", f"sqlite:///{(tmp_path / 'separate.db').as_posix()}")
    assert backup.restore(good) is None
    assert backup.verify(tmp_path / "separate.db") == backup.verify(good)


def test_retention_is_off_until_chosen(client):
    visitor_lead(client, name="Old Closed", phone="9855500001")
    with db.SessionLocal() as s:
        e = s.scalar(select(db.Enquiry).where(db.Enquiry.name == "Old Closed"))
        e.status, e.created_at = "closed", db.now() - timedelta(days=400)
        s.commit()
        assert retention.apply(s) == {"visitor_sessions": 0, "enquiries": 0}
        s.add(db.Setting(key="retention.closed_lead_days", value="365"))
        s.add(db.RequestEvent(enquiry_id=e.id, kind="status", text="closed today"))
        s.commit()
        assert retention.apply(s, dry_run=True)["enquiries"] == 0  # recently handled: keep
        s.query(db.RequestEvent).filter_by(enquiry_id=e.id).delete()
        s.query(db.Setting).filter_by(key="retention.closed_lead_days").delete()
        s.commit()
    h = login(client)
    assert client.put("/api/admin/retention", headers=h, json={"chat_days": 5, "closed_lead_days": 0}).status_code == 422
    preview = client.put("/api/admin/retention", headers=h, json={"chat_days": 0, "closed_lead_days": 365}).json()
    assert preview["enquiries"] == 1
    assert client.post("/api/admin/retention/run", headers=h).json()["enquiries"] == 1
    assert client.get("/api/admin/leads?q=Old Closed").json()["total"] == 0
    client.put("/api/admin/retention", headers=h, json={"chat_days": 0, "closed_lead_days": 0})


def test_password_change_signs_out(client):
    with db.SessionLocal() as s:
        s.add(db.AdminUser(username="changer", password_hash=security.hasher.hash(PASSWORD), role="viewer"))
        s.commit()
    h = login(client, "changer")
    assert client.post("/api/admin/password", headers=h, json={"current": "no", "new": "A-new-long-passphrase-7"}).status_code == 403
    assert client.post("/api/admin/password", headers=h, json={"current": PASSWORD, "new": "short"}).status_code == 422
    assert client.post("/api/admin/password", headers=h, json={"current": PASSWORD, "new": "A-new-long-passphrase-7"}).status_code == 200
    assert client.get("/api/admin/me").status_code == 401


def test_webhook_screen_and_receiver_checks(client, monkeypatch):
    h = login(client)
    assert client.post("/api/admin/webhooks/test", headers=h).status_code == 400  # not configured
    got = []
    monkeypatch.setattr(config, "WEBHOOK_URL", "https://example.test/hook/secret-path")
    monkeypatch.setattr(config, "WEBHOOK_SECRET", "k" * 32)

    class Ok:
        def raise_for_status(self):
            pass

    monkeypatch.setattr(notify.httpx, "post", lambda url, content, headers, **kw: got.append((content, headers)) or Ok())
    assert client.post("/api/admin/webhooks/test", headers=h).json()["state"] == "sent"
    body, head = got[-1]
    assert notify.verify_signature("k" * 32, body, head["X-MIDM-Timestamp"], head["X-MIDM-Signature"])
    assert not notify.verify_signature("x" * 32, body, head["X-MIDM-Timestamp"], head["X-MIDM-Signature"])
    assert not notify.verify_signature("k" * 32, body, "1000", head["X-MIDM-Signature"])
    screen = client.get("/api/admin/webhooks").json()
    assert screen["configured"] and "secret-path" not in json.dumps(screen)
    event = next(e for e in screen["events"] if e["state"] == "sent")
    assert client.post("/api/admin/webhooks/retry", headers=h, json={"event_id": event["event_id"]}).status_code == 409


def test_config_errors_ai_status_and_headers(client):
    h = login(client)
    cfg = client.get("/api/admin/config").json()
    assert cfg["ollama_is_local"] and "secret" not in json.dumps(cfg).lower()
    status = client.get("/api/admin/ai-status").json()
    assert status["reachable"] is False
    assert isinstance(client.get("/api/admin/errors").json(), list)
    assert "not reachable" in client.post("/api/admin/llm/test", headers=h).json()["message"]
    assert client.get("/admin").headers.get("x-frame-options") in ("DENY", None)
    viewer = login(client, "view")
    for path in ("/api/admin/leads", "/api/admin/webhooks", "/api/admin/backups", "/api/admin/config", "/api/admin/errors"):
        assert client.get(path).status_code == 403, path
    assert client.post("/api/admin/competitors", headers=viewer, json={"name": "No", "website": "https://a.example"}).status_code == 403
    client.cookies.clear()


def test_redirect_to_non_web_address_is_refused(monkeypatch):
    replies = iter([(404, {}, ""), (302, {"location": "mailto:x@example.com"}, "")])
    monkeypatch.setattr(competitors, "checked_get", lambda client, url: next(replies))
    with pytest.raises(ValueError):
        competitors.fetch("https://a.example/")
