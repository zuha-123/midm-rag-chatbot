import pytest

from app import chat


@pytest.mark.parametrize("question", ["I want to talk to a human", "Connect me with a counsellor",
                                      "counsellor se baat karni hai", "मुझे किसी इंसान से बात करनी है", "मला व्यक्तीशी बोलायचे आहे"])
def test_escalation_phrases(question):
    assert chat.HUMAN.search(question)


@pytest.mark.parametrize("question", ["Who are the trainers?", "Can a working person join?", "What is the fee?"])
def test_normal_questions_not_escalated(question):
    assert not chat.HUMAN.search(question)
