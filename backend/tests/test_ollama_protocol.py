import pytest

import fake_ollama
from app import chat, config, db, rag, vectors
from app.main import initialise


@pytest.fixture
def ollama(monkeypatch):
    server, url = fake_ollama.start()
    monkeypatch.setattr(config, "OLLAMA_URL", url)
    monkeypatch.setattr(config, "USE_VECTORS", True)
    initialise()
    fake_ollama.requests.clear()
    with db.SessionLocal() as s:  # other tests save admin overrides
        s.query(db.Setting).filter(db.Setting.key.like("llm.%")).delete(synchronize_session=False)
        s.commit()
    with db.SessionLocal() as s:
        d = db.Document(kind="page", title="Alumni evenings", status="approved")
        rag.set_content(s, d, "The alumni club offers mentoring circles for learners.")
        s.commit()
        try:
            yield s
        finally:
            s.delete(d)
            s.commit()
    server.shutdown()


def answer(s, mode, text):
    fake_ollama.reply["text"] = text
    out = chat.answer(s, {"mode": mode}, "alumni mentoring circles")
    pieces = []
    try:
        def raw():
            for piece in rag.generate(*out["stream"]):
                pieces.append(piece)
                yield piece
        shown = list(rag.guarded(raw(), out["stream"][1]))
        chat.finish_llm(out, "".join(pieces))
    except rag.Ungrounded:
        shown = []
        chat.reject_ungrounded(out)
    return out, shown


def test_embeddings_are_indexed_and_searched(ollama):
    assert rag.reindex(ollama).startswith("indexed") and vectors.count() > 0
    assert rag.retrieve(ollama, "alumni")[0]["sim"] > 0.9


@pytest.mark.parametrize("mode,tokens", [("quick", 180), ("thinking", 600)])
def test_modes_stream_over_http(ollama, mode, tokens):
    out, shown = answer(ollama, mode, "The alumni club offers mentoring circles for learners.")
    assert len(shown) > 1 and out["status"] == "answered"
    body = [b for path, b in fake_ollama.requests if path == "/api/chat"][-1]
    assert body["stream"] is True and body["options"]["num_predict"] == tokens


def test_invented_fee_is_never_shown(ollama):
    out, shown = answer(ollama, "quick", "The alumni club costs ₹99999 every year for learners.")
    assert out["status"] == "low_confidence" and "99999" not in "".join(shown) + out["answer"]
