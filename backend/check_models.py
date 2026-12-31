"""REAL model acceptance test. Run on the computer that has Ollama:

    ollama pull qwen2.5:1.5b
    ollama pull embeddinggemma
    python check_models.py

It uses a temporary copy of your database, so your data is not changed. It writes model_report.txt.
"""
import shutil
import sqlite3
import sys
import tempfile
import time
from contextlib import closing
from pathlib import Path

from app import config

work = Path(tempfile.mkdtemp())
live = config.DATA_DIR / "midm.db"
if config.DATABASE_URL.startswith("sqlite:///"):
    live = Path(config.DATABASE_URL.removeprefix("sqlite:///"))
if live.exists():
    with closing(sqlite3.connect(live)) as a, closing(sqlite3.connect(work / "midm.db")) as b:
        a.backup(b)
config.DATA_DIR, config.USE_VECTORS = work, True
config.DATABASE_URL = f"sqlite:///{(work / 'midm.db').as_posix()}"

from app import chat, db, rag, vectors  # noqa: E402  (must follow the redirect above)
from app.main import initialise  # noqa: E402

IN_SCOPE = ["What courses do you offer?", "आप कौन-कौन से कोर्स करवाते हैं?", "MIDM mein kaunse courses available hain?",
            "MIDM मध्ये कोणते कोर्स उपलब्ध आहेत?", "Can I learn to get websites ranked on search?", "विज्ञापन चलाना सिखाते हैं?"]
OUT_OF_SCOPE = ["Do you have a hostel?", "Who won the cricket match?", "क्या हॉस्टल है?", "मला केक बनवायला शिकवाल का?"]
report, failures = [], []


def say(line=""):
    print(line)
    report.append(line)


def check(ok, what):
    say(f"{'PASS' if ok else 'FAIL'}  {what}")
    if not ok:
        failures.append(what)


initialise()
with db.SessionLocal() as s:
    llm = rag.llm_settings(s)
    say(f"Answer model: {llm['model']}   Embedding model: {llm['embed_model']}")
    result = rag.reindex(s, "model check")
    check(result.startswith("indexed") and vectors.count() > 0, f"real embeddings and vector index: {result}")
    if failures:
        sys.exit("Stop: Ollama or the embedding model is not available.")

    say("\n--- Vector similarity (in-scope should score higher than out-of-scope)")
    scores = {}
    for label, questions in (("in", IN_SCOPE), ("out", OUT_OF_SCOPE)):
        for q in questions:
            hits = rag.retrieve(s, q)
            qv = rag.embed([q], "query")[0]
            rows = s.query(db.Chunk).join(db.Document).filter(db.Document.status.in_(rag.TRUSTED)).all()
            sims = vectors.similarities(qv, [vectors.key(llm["embed_model"], rag.vector_text(c)) for c in rows])
            best = max(sims.values(), default=0)
            scores.setdefault(label, []).append(best)
            say(f"{label:4} best={best:.2f} hybrid_hits={len(hits)}  {q}")
    low, high = min(scores["in"]), max(scores["out"])
    check(low > high, f"separation: lowest in-scope {low:.2f}, highest out-of-scope {high:.2f}; "
                      f"suggested MIN_VECTOR_SIM={(low + high) / 2:.2f} (now {config.MIN_VECTOR_SIM})")

    say("\n--- Generation: Quick and Thinking, streamed and grounded")
    hits = rag.retrieve(s, "What is covered in SEO?", top_k=4)
    check(bool(hits), "hybrid retrieval returns SEO content")
    for mode in ("quick", "thinking"):
        for language in ("English", "Hindi", "Marathi", "Hinglish"):
            start, first, pieces = time.perf_counter(), None, []
            try:
                for piece in rag.guarded(rag.generate("What is covered in SEO?", hits, language, mode, llm), hits):
                    first = first or time.perf_counter() - start
                    pieces.append(piece)
                check(len(pieces) > 1, f"{mode} {language}: first words {first or 0:.1f}s, total {time.perf_counter() - start:.1f}s")
                say("      " + "".join(pieces).replace("\n", " "))
            except rag.Ungrounded as exc:
                check(False, f"{mode} {language}: model invented a number or link (correctly blocked): {exc.args[0][:200]}")
            except Exception as exc:
                check(False, f"{mode} {language}: {type(exc).__name__}")

    say("\n--- Unknown answers must not be invented")
    for q in ["Do you have a hostel?", "What is the fee for the pilot training course?"]:
        out = chat.answer(s, {}, q)
        if "stream" in out:
            try:
                chat.finish_llm(out, "".join(rag.generate(*out["stream"])))
            except Exception as exc:
                check(False, f"{q}: {type(exc).__name__}")
                continue
        say(f"      {q} -> [{out['status']}] {out['answer'][:200]}")

say(f"\n{len(failures)} failure(s). A person must still read the answers above, especially Hindi, Marathi and Hinglish.")
Path("model_report.txt").write_text("\n".join(report), encoding="utf-8")
shutil.rmtree(work, ignore_errors=True)
sys.exit(1 if failures else 0)
