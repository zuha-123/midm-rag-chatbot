"""Turns a question into an answer. Sensitive facts use fixed sourced text, not the LLM."""
import logging
import re

from sqlalchemy import select

from . import config, db, nlu, rag, seed
from .hinglish import ANSWERS as HINGLISH

log = logging.getLogger("midm")
TOPIC_INTENTS = set(seed.ANSWERS)


def L(lang, en, hi, mr, hinglish=None):
    return {"en": en, "hi": hi, "hinglish": hinglish or hi, "mr": mr}[lang]


def fallback(lang):
    return L(lang, "I don't have verified information on that. Please contact MIDM on 9011073741 or use the enquiry page.",
             "इसकी पुष्ट जानकारी मेरे पास नहीं है। कृपया MIDM से 9011073741 पर या enquiry page से संपर्क करें।",
             "याची खात्रीशीर माहिती माझ्याकडे नाही. कृपया MIDM शी 9011073741 वर किंवा enquiry page द्वारे संपर्क साधा.",
             "Iski verified jaankari mere paas nahi hai. Please MIDM se 9011073741 par ya enquiry form se contact karein.")


def suggestions(lang, intent, course):
    name = next((c["name"] for c in seed.COURSES if c["slug"] == course), "")
    if name:
        other = "SEO" if course != "seo" else "Google PPC"
        return L(lang, [f"What is in the {name} syllabus?", f"Is {name} suitable for beginners?", f"Compare {name} and {other}"],
                 [f"{name} का सिलेबस क्या है?", f"क्या {name} beginners के लिए है?", f"{name} और {other} की तुलना"],
                 [f"{name} चा सिलेबस काय आहे?", f"{name} beginners साठी आहे का?", f"{name} आणि {other} तुलना"])
    base = L(lang, ["What courses do you offer?", "What is the course fee?", "Can I attend a free demo?", "Where are your branches?", "What are the batch timings?"],
             ["कौन से कोर्स हैं?", "फीस कितनी है?", "क्या मुफ़्त डेमो है?", "ब्रांच कहाँ है?", "बैच का समय क्या है?"],
             ["कोणते कोर्स आहेत?", "फी किती आहे?", "मोफत डेमो आहे का?", "शाखा कुठे आहेत?", "बॅचच्या वेळा काय आहेत?"])
    skip = {"course": 0, "fee": 1, "demo": 2, "branch": 3, "batch": 4}.get(intent)
    return [q for i, q in enumerate(base) if i != skip][:3]


def course_card(session, slug, lang):
    c = session.get(db.Course, slug)
    topics = "\n".join(f"- {t}" for t in c.topics)
    fee = c.fee or (L(lang, "ask 'What is the course fee?' for the website's Digital Marketing fee",
                      "वेबसाइट की Digital Marketing फीस के लिए 'फीस कितनी है?' पूछें",
                      "वेबसाइटवरील Digital Marketing फीसाठी 'फी किती आहे?' विचारा",
                      "website ki Digital Marketing fee ke liye 'fees kitni hai?' poochhein") if slug == "digital-marketing" else
                    L(lang, "not published; ask MIDM", "प्रकाशित नहीं; MIDM से पूछें", "प्रकाशित नाही; MIDM ला विचारा", "publish nahi hui; MIDM se poochhein"))
    head = L(lang, "Topics", "विषय", "विषय")
    label = L(lang, "Fee", "फीस", "फी")
    return f"**{c.name}**\n{c.purpose}.\n\n{head}:\n{topics}\n\n{label}: {fee}", [{"title": c.name, "url": c.url}]


def comparison(session, a, b, lang):
    x, y = session.get(db.Course, a), session.get(db.Course, b)
    rows = [(L(lang, "Purpose", "उद्देश्य", "उद्देश"), x.purpose, y.purpose),
            (L(lang, "Topics", "विषय", "विषय"), ", ".join(x.topics), ", ".join(y.topics)),
            (L(lang, "Skills", "कौशल", "कौशल्ये"), x.skills, y.skills),
            (L(lang, "Applications", "उपयोग", "उपयोग"), x.applications, y.applications),
            (L(lang, "Career relevance", "करियर", "करिअर"), x.career, y.career)]
    table = f"| | {x.name} | {y.name} |\n|---|---|---|\n" + "\n".join(f"| {r[0]} | {r[1]} | {r[2]} |" for r in rows)
    note = L(lang, "Topics come from the course pages; skills and career lines are general guidance. No job or salary is guaranteed.",
             "विषय कोर्स पेज से हैं; कौशल और करियर सामान्य मार्गदर्शन है। नौकरी या सैलरी की गारंटी नहीं।",
             "विषय कोर्स पानांवरून आहेत; कौशल्य आणि करिअर हे सामान्य मार्गदर्शन आहे. नोकरी किंवा पगाराची हमी नाही.")
    return f"{table}\n\n{note}", [{"title": x.name, "url": x.url}, {"title": y.name, "url": y.url}]


GOALS = {"business": r"business|व्यवसाय|बिज़नेस|vyavsay", "freelance": r"freelanc|फ्रीलांस|फ्रीलान्स",
         "job": r"\bjob\b|career|naukri|nokri|नौकरी|नोकरी"}
CONTINUES = r"^\W*(and|also|what about|how about|same for|aur|ani|और|आणि)(?!\w)"
BEGINNER = r"fresher|beginner|new to|completely new|no experience|student|नया|नई|नवीन|फ्रेशर|\bnaya\b|\bnavin\b"
EXPERIENCED = r"experienced|some experience|i have experience|already (know|work)|years|अनुभव|anubhav"


def guidance(state, text, lang):
    """Asks at most two questions (experience, then goal), then recommends."""
    low = text.lower()
    if re.search(BEGINNER, low):
        state["level"] = "beginner"
    elif re.search(EXPERIENCED, low):
        state["level"] = "experienced"
    for goal, pattern in GOALS.items():
        if re.search(pattern, low):
            state["goal"] = goal
    if "level" not in state:
        state["awaiting"] = "level"
        return L(lang, "Great! Are you completely new to digital marketing, or do you have some experience?",
                 "बढ़िया! क्या आप डिजिटल मार्केटिंग में बिल्कुल नए हैं, या कुछ अनुभव है?",
                 "छान! तुम्ही डिजिटल मार्केटिंगमध्ये पूर्णपणे नवीन आहात, की काही अनुभव आहे?"), []
    if "goal" not in state:
        state["awaiting"] = "goal"
        return L(lang, "Are you learning for a job, your own business, or freelancing?",
                 "आप नौकरी, अपने व्यवसाय या freelancing में से किसके लिए सीखना चाहते हैं?",
                 "तुम्ही नोकरी, स्वतःचा व्यवसाय की freelancing यापैकी कशासाठी शिकत आहात?"), []
    state.pop("awaiting", None)
    if state["level"] == "beginner":
        slug, extra = "digital-marketing", ""
    elif state["goal"] == "business":
        slug, extra = "performance", "Google PPC"
    else:
        slug, extra = "performance", "SEO / Web Analytics"
    course = next(c for c in seed.COURSES if c["slug"] == slug)
    state["course"] = slug
    topics = ", ".join(course["topics"][:5])
    also = f" ({extra})" if extra else ""
    return L(lang, f"A good starting point is **{course['name']}**{also}. It covers {topics}. This is a suggestion based on your answers; MIDM can confirm the right batch in a free demo.",
             f"आपके लिए **{course['name']}**{also} से शुरुआत अच्छी रहेगी। इसमें {topics} शामिल हैं। यह आपके जवाबों पर आधारित सुझाव है; मुफ़्त डेमो में MIDM से पुष्टि करें।",
             f"तुमच्यासाठी **{course['name']}**{also} पासून सुरुवात चांगली ठरेल. यात {topics} आहेत. ही तुमच्या उत्तरांवर आधारित सूचना आहे; मोफत डेमोमध्ये MIDM कडून खात्री करा."), [{"title": course["name"], "url": course["url"]}]


HUMAN = re.compile(
    r"\b(talk|speak|chat|connect)( me)? (to|with) (a |an |the )?(real |live )?(human|person|someone|agent|counsell?or)\b|"
    r"\breal person\b|\bhuman (agent|support)\b|\b(insaan|counsell?or) se baat\b|"
    r"(इंसान|व्यक्ति|काउंसलर) से बात|(माणसाशी|व्यक्तीशी|समुपदेशकाशी) बोल", re.I)


def answer(session, state, question, preferred="", history=()):
    """Returns a dict. If 'stream' is set the caller consumes LLM tokens then calls finish_llm()."""
    lang = nlu.detect_language(question, preferred or "")
    # keep the conversation's language for very short follow-ups
    if not preferred and lang == "en" and len(question.split()) <= 3 and state.get("lang"):
        lang = state["lang"]
    state["lang"] = lang
    mentioned = nlu.find_courses(question)
    intent = nlu.detect_intent(question)
    # "and for weekends?" / "what about SEO?" continue the previous topic
    if intent in ("general", "course") and state.get("last_intent") and len(question.split()) <= 6 and re.search(CONTINUES, question.lower()):
        intent = state["last_intent"]
    if intent in TOPIC_INTENTS - {"course"}:
        state["last_intent"] = intent
    elif intent not in ("general", "greeting"):
        state.pop("last_intent", None)
    out = {"language": lang, "intent": intent, "sources": [], "confidence": 1.0, "status": "answered"}

    def done(text, **extra):
        out.update(answer=text, course=state.get("course", ""), suggestions=suggestions(lang, out["intent"], state.get("course", "")), **extra)
        return out

    if nlu.INJECTION.search(question):
        out.update(intent="blocked")
        return done(L(lang, "I can only help with MIDM course and admission questions.", "मैं केवल MIDM के कोर्स और प्रवेश से जुड़े सवालों में मदद कर सकता हूँ।",
                      "मी फक्त MIDM कोर्स आणि प्रवेशाबद्दल मदत करू शकतो."), status="blocked", confidence=0.0)
    if len(mentioned) == 1:
        state["course"] = mentioned[0]

    if HUMAN.search(question):
        out.update(intent="human_support")
        return done(L(lang, "Sure. Use the button to talk to a person and leave your details, or call / WhatsApp MIDM on 9011073741.",
                      "ज़रूर। किसी व्यक्ति से बात करने वाला बटन दबाकर अपनी जानकारी दें, या 9011073741 पर कॉल / WhatsApp करें।",
                      "नक्की. व्यक्तीशी बोलण्यासाठीचे बटण दाबून तुमची माहिती द्या, किंवा 9011073741 वर कॉल / WhatsApp करा.",
                      "Zaroor. Person se baat karne wala button dabakar apni details dein, ya 9011073741 par call / WhatsApp karein."))

    # admin-written FAQs win over built-in text
    faq = rag.retrieve(session, question, top_k=1, kind="faq", semantic=False)  # word match only: no model call
    if faq and faq[0]["coverage"] >= 0.75 and (len(nlu.keywords(question)) >= 2 or
                                              set(nlu.keywords(question)) == set(nlu.keywords(faq[0]["chunk"].document.title))):
        doc = faq[0]["chunk"].document
        out["sources"] = [{"title": doc.title, "url": doc.url, "document_id": doc.id}]
        return done(doc.content, confidence=faq[0]["confidence"])

    if intent == "thanks":
        return done(L(lang, "You're welcome! Ask me anything else about MIDM courses or admission.",
                      "आपका स्वागत है! MIDM के कोर्स या प्रवेश के बारे में और कुछ पूछें।",
                      "स्वागत आहे! MIDM कोर्स किंवा प्रवेशाबद्दल आणखी काही विचारा.",
                      "Aapka swagat hai! MIDM courses ya admission ke baare mein aur kuch poochhein."))
    if intent == "greeting":
        return done(L(lang, "Hello! I can help with MIDM courses, batches, admission and placement assistance. What would you like to know?",
                      "नमस्ते! मैं MIDM के कोर्स, बैच, प्रवेश और प्लेसमेंट सहायता के बारे में मदद कर सकता हूँ। आप क्या जानना चाहते हैं?",
                      "नमस्कार! मी MIDM कोर्स, बॅच, प्रवेश आणि प्लेसमेंट सहाय्याबद्दल मदत करू शकतो. तुम्हाला काय जाणून घ्यायचे आहे?"))
    if intent == "comparison":
        pair = mentioned[:2]
        if len(pair) == 1 and state.get("previous_course") not in (None, pair[0]):
            pair = [state["previous_course"], pair[0]]
        if len(pair) < 2:
            return done(L(lang, "Which two courses should I compare? For example: SEO and Google PPC.", "किन दो कोर्स की तुलना करूँ? जैसे SEO और Google PPC.",
                          "कोणत्या दोन कोर्सची तुलना करू? उदा. SEO आणि Google PPC."), status="clarify")
        text, sources = comparison(session, *pair, lang)
        out["sources"] = sources
        return done(text)
    if len(mentioned) == 1:
        state["previous_course"] = mentioned[0]

    if intent == "guidance" or (state.get("awaiting") and intent in ("general", "course", "placement", "mode")):
        out["intent"] = "guidance"
        text, sources = guidance(state, question, lang)
        out["sources"] = sources
        return done(text)
    state.pop("awaiting", None)

    course = mentioned[0] if mentioned else state.get("course")
    follow_up = bool(re.search(r"\b(it|this|that|iska|isme|yacha)\b|इसका|इसमें|याचा|यात", question.lower()))
    if intent == "syllabus" or (intent in ("course", "general") and mentioned):
        if course:
            text, sources = course_card(session, course, lang)
            out["sources"] = sources
            return done(text)
        return done(L(lang, "Which course's syllabus: Digital Marketing, SEO, Google PPC, Web Analytics, Social Media or Performance Marketing?",
                      "किस कोर्स का सिलेबस: Digital Marketing, SEO, Google PPC, Web Analytics, Social Media या Performance Marketing?",
                      "कोणत्या कोर्सचा सिलेबस: Digital Marketing, SEO, Google PPC, Web Analytics, Social Media की Performance Marketing?"), status="clarify")
    # a fee or duration that an admin verified for this course wins over the general text
    if intent in ("fee", "duration") and (mentioned or follow_up) and course:
        c = session.get(db.Course, course)
        value = c and getattr(c, intent)
        if value:
            label = L(lang, "Fee", "फीस", "फी", "Fee") if intent == "fee" else L(lang, "Duration", "अवधि", "कालावधी", "Duration")
            out["sources"] = [{"title": c.name, "url": c.url}]
            return done(f"{c.name} - {label}: {value}")
    if intent == "duration":
        intent = "batch"  # the batch entry is where the website states the length
    if intent in TOPIC_INTENTS:
        title, url, texts = seed.ANSWERS[intent]
        # the knowledge base controls this answer: retiring the entry removes it, editing replaces it
        docs = session.scalars(select(db.Document).where(db.Document.title.in_([f"Topic: {intent}", title]),
                               db.Document.status.in_(rag.TRUSTED)).order_by(db.Document.updated_at.desc())).all()
        docs = [d for d in docs if rag.usable(d)]
        if not docs:
            return done(fallback(lang), status="unanswered", confidence=0.0)
        doc = next((d for d in docs if d.title.startswith("Topic: ")), docs[0])
        out["sources"] = [{"title": title, "url": doc.url or url}]
        unchanged = doc.content_hash == rag.content_hash(texts["en"])
        text = (HINGLISH[intent] if lang == "hinglish" else texts[lang]) if unchanged else doc.content
        if course and follow_up and intent == "fee":
            text = f"{next(c['name'] for c in seed.COURSES if c['slug'] == course)}: {text}"
        return done(text)

    mode = state.get("mode", "quick")
    results = rag.retrieve(session, question, top_k=rag.MODES[mode]["top_k"])
    if not results and history and (follow_up or len(nlu.keywords(question)) <= 2 or re.search(CONTINUES, question.lower())):
        name = next((c["name"] for c in seed.COURSES if c["slug"] == course), "")
        results = rag.retrieve(session, f"{history[-1][0]} {name} {question}", top_k=rag.MODES[mode]["top_k"])
    if not results:
        return done(fallback(lang), status="unanswered", confidence=0.0)
    out["sources"] = [{"title": d.title, "url": d.url, "document_id": d.id} for d in {r["chunk"].document.id: r["chunk"].document for r in results}.values()]
    out["confidence"] = results[0]["confidence"]
    if lang in ("hi", "mr", "hinglish") and not config.ALLOW_LLM_INDIC:
        excerpt = results[0]["chunk"].content[:400]
        return done(L(lang, "", "इससे जुड़ी वेबसाइट की जानकारी (अंग्रेज़ी में):", "संबंधित वेबसाइट माहिती (इंग्रजीत):") + "\n\n" + excerpt, status="low_confidence")
    name = {"en": "English", "hi": "Hindi", "mr": "Marathi", "hinglish": "Hinglish"}[lang]
    done("", stream=(question, results, name, mode, rag.llm_settings(session), list(history)))
    return out


def reject_ungrounded(out):
    log.warning("answer rejected: numbers or links not present in context")
    out.update(answer=fallback(out["language"]), status="low_confidence")


def finish_llm(out, text):
    """Reject answers the model could not ground."""
    results = out["stream"][1]
    if not text.strip() or "NOT_FOUND" in text:
        out.update(answer=fallback(out["language"]), status="unanswered", sources=[], confidence=0.0)
    elif rag.unsupported_numbers(text, results):
        reject_ungrounded(out)
    else:
        out["answer"] = text.strip()
