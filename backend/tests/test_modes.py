from app import rag


def test_modes_change_the_model_request(monkeypatch):
    sent = []

    def fake(method, url, json, **kw):
        sent.append(json["options"])
        raise RuntimeError("stop")

    monkeypatch.setattr(rag.httpx, "stream", fake)
    for mode in ("quick", "thinking"):
        try:
            list(rag.generate("q", [], "English", mode))
        except RuntimeError:
            pass
    assert sent[0]["num_predict"] < sent[1]["num_predict"]
