import os
import subprocess
import sys
from pathlib import Path

import pytest

from app import chat, config, db, rag, seed
from app.hinglish import ANSWERS as HINGLISH
from app.main import initialise

BACKEND = Path(__file__).resolve().parent.parent


def ask(question, **state):
    initialise()
    with db.SessionLocal() as s:
        return chat.answer(s, dict(state), question)


def test_machine_wide_database_settings_are_ignored(tmp_path):
    env = {**os.environ, "DATABASE_URL": "sqlite:////gigante/gigante.db", "DATA_DIR": "/gigante",
           "MIDM_DATA_DIR": str(tmp_path), "MIDM_ENV_FILE": ""}
    out = subprocess.run([sys.executable, "-c", "from app import config; print(config.DATABASE_URL)"],
                         cwd=BACKEND, env=env, capture_output=True, text=True, check=True).stdout
    assert "gigante" not in out and str(tmp_path) in out


def test_old_website_content_is_never_used():
    initialise()
    with db.SessionLocal() as s:
        d = db.Document(kind="faq", title="Zebra hostel rooms", url="https://midm.co.in/x", status="approved")
        rag.set_content(s, d, "Zebra hostel rooms are available for testing only.")
        s.commit()
        try:
            assert chat.answer(s, {}, "Zebra hostel rooms")["status"] == "unanswered"
        finally:
            s.delete(d)
            s.commit()


@pytest.mark.parametrize("question,intent", [
    ("How long is the course?", "duration"), ("course duration", "duration"), ("Who is eligible?", "admission"),
    ("qualification required", "admission"), ("What is the training schedule?", "batch"), ("thanks", "thanks"), ("bye", "thanks")])
def test_everyday_questions(question, intent):
    out = ask(question)
    assert (out["intent"], out["status"]) == (intent, "answered")


def test_translations_add_no_numbers():
    assert set(HINGLISH) == set(seed.ANSWERS)
    for key, (_, _, texts) in seed.ANSWERS.items():
        known = set(rag.NUMBER.findall(texts["en"].replace(",", "")))
        assert set(rag.NUMBER.findall(HINGLISH[key].replace(",", ""))) <= known, key
    assert "Pune mein ₹20,000" in ask("fees kitni hai")["answer"]


def test_admin_verified_course_fee_is_answered():
    initialise()
    with db.SessionLocal() as s:
        course = s.get(db.Course, "seo")
        course.fee = "Test value only"
        s.commit()
        try:
            assert chat.answer(s, {}, "What is the SEO course fee?")["answer"] == "SEO - Fee: Test value only"
        finally:
            course.fee = ""
            s.commit()


def test_only_the_new_website_can_be_read():
    from app.admin import fetch_page
    for url in ("https://midm.co.in/", "http://midm-website-v3.vercel.app/", "https://127.0.0.1/"):
        with pytest.raises(ValueError):
            fetch_page(url)
    assert config.ALLOWED_INGEST_HOSTS == {"midm-website-v3.vercel.app"}
