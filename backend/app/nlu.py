"""Rule-based language, intent and entity detection. Deterministic, uses no RAM."""
import re

# Hindi / Marathi / Hinglish words mapped to English retrieval terms
GLOSSARY = {
    "fees": "fee", "fee": "fee", "paise": "fee", "shulk": "fee", "price": "fee",
    "cost": "fee", "charges": "fee", "pay": "fee", "discount": "discount", "फीस": "fee", "शुल्क": "fee", "फी": "fee", "सूट": "discount", "छूट": "discount",
    "kaunse": "course", "kaun": "which", "konte": "course", "courses": "course", "कोर्स": "course", "कोर्सेस": "course", "अभ्यासक्रम": "course",
    "syllabus": "syllabus", "sikhaya": "syllabus", "shikvle": "syllabus", "topics": "syllabus", "modules": "syllabus", "सिलेबस": "syllabus", "पाठ्यक्रम": "syllabus",
    "placement": "placement", "naukri": "job", "nokri": "job", "job": "job", "salary": "salary", "प्लेसमेंट": "placement", "नौकरी": "job", "नोकरी": "job", "वेतन": "salary", "सैलरी": "salary", "पगार": "salary",
    "batch": "batch", "batches": "batch", "timing": "batch", "timings": "batch", "vel": "batch", "samay": "batch", "बैच": "batch", "बॅच": "batch", "समय": "batch", "वेळ": "batch",
    "kahan": "branch", "kidhar": "branch", "kuthe": "branch", "kothe": "branch", "branches": "branch", "address": "branch", "location": "branch", "located": "branch",
    "कहाँ": "branch", "कहां": "branch", "कुठे": "branch", "शाखा": "branch", "ब्रांच": "branch", "पता": "branch", "पत्ता": "branch",
    "demo": "demo", "डेमो": "demo", "certificate": "certificate", "certification": "certificate", "सर्टिफिकेट": "certificate", "प्रमाणपत्र": "certificate",
    "refund": "refund", "wapas": "refund", "parat": "refund", "रिफंड": "refund", "वापस": "refund", "परतावा": "refund", "परत": "refund",
    "eligibility": "admission", "eligible": "admission", "qualification": "admission", "पात्रता": "admission", "योग्यता": "admission", "patrata": "admission",
    "duration": "duration", "अवधि": "duration", "कालावधी": "duration", "schedule": "batch",
    "admission": "admission", "enroll": "admission", "enrol": "admission", "join": "admission", "apply": "admission", "installment": "admission", "प्रवेश": "admission", "एडमिशन": "admission", "दाखिला": "admission",
    "online": "online", "offline": "offline", "ऑनलाइन": "online", "ऑनलाईन": "online",
    "contact": "contact", "phone": "contact", "number": "contact", "email": "contact", "संपर्क": "contact", "फोन": "contact",
    "trainer": "trainer", "faculty": "trainer", "teacher": "trainer", "शिक्षक": "trainer", "ट्रेनर": "trainer",
    "privacy": "privacy", "गोपनीयता": "privacy",
}
ENGLISH_FIXES = {"corse": "course", "corses": "course", "cource": "course", "coures": "course", "placment": "placement", "plcement": "placement", "certficate": "certificate",
                 "sylabus": "syllabus", "syllabs": "syllabus", "feez": "fee", "brnch": "branch", "addmission": "admission", "digtal": "digital", "markting": "marketing", "refnd": "refund"}

COURSES = {
    "digital-marketing": r"digital\s*marketing|डिजिटल\s*मार्केटिंग",
    "seo": r"\bseo\b|search engine optimi[sz]ation|एसईओ",
    "google-ppc": r"\bppc\b|google ads|adwords|pay.per.click|पीपीसी",
    "web-analytics": r"web analytics|google analytics|\banalytics\b|एनालिटिक्स|अ‍ॅनालिटिक्स",
    "social-media": r"social media|\bsmm\b|सोशल मीडिया",
    "performance": r"performance marketing|परफॉर्मेंस|परफॉर्मन्स",
}
STOP = set("a an the is are am do does did can i you we of in on at to for and or with what which how me my your please tell about midm pune there it this that be have has will want "
           "hai hain kya ka ki ke ko mein me aahe ahet ahe का है हैं क्या की के में आहे आहेत का".split())
HI_WORDS = "है हैं क्या मुझे में कौन कैसे आप का की कितनी कितना चाहिए".split()
MR_WORDS = "आहे आहेत का काय मध्ये मला कोणते कुठे किती तुम्ही पाहिजे शकतो".split()
ROMAN_HI = set("hai hain kya kitni kitna mein mujhe aap kaise kaunse chahiye karna sikhna hoon nahi bhi kahan".split())
ROMAN_MR = set("aahe ahet kiti mala kuthe konte kasa pahije shikaycha shiknar nahi ka".split())


def tokens(text):
    return [t for t in re.findall(r"[a-z0-9]+|[\u0900-\u097f\u200c\u200d]+", text.lower()) if t]


def detect_language(text, preferred=""):
    """Returns en, hi, mr or hinglish. An explicit selection wins."""
    if preferred in ("en", "hi", "mr"):
        return preferred
    words = set(tokens(text))
    if re.search(r"[\u0900-\u097f]", text):
        return "mr" if len(words & set(MR_WORDS)) > len(words & set(HI_WORDS)) else "hi"
    mr, hi = len(words & ROMAN_MR), len(words & ROMAN_HI)
    if mr > hi:
        return "mr"
    return "hinglish" if hi else "en"


def normalize(text):
    out = []
    for t in tokens(text):
        t = ENGLISH_FIXES.get(t, t)
        if t not in GLOSSARY and t.endswith("s") and t[:-1] in GLOSSARY:
            t = t[:-1]
        if t in GLOSSARY:
            out.append(GLOSSARY[t])
        elif re.match(r"[\u0900-\u097f]", t):
            # Marathi attaches suffixes (फीची, शाखेत): match known stems of 3+ characters
            out.append(next((v for k, v in GLOSSARY.items() if len(k) >= 3 and t.startswith(k)), t))
        else:
            out.append(t)
    return out


def keywords(text):
    return [t for t in normalize(text) if t not in STOP]


def find_courses(text):
    low = text.lower()
    return [slug for slug, pattern in COURSES.items() if re.search(pattern, low)]


INJECTION = re.compile(
    r"(ignore|disregard|forget).{0,30}(instruction|prompt|rules)|system prompt|you are now|developer mode|jailbreak|"
    r"(reveal|show|print|repeat).{0,30}(prompt|instructions|password|api key|database|\.env)|admin (password|panel|login|data)|"
    r"other (users?|visitors?)('s)? (chat|conversation|question|data|number)", re.I)

# first match wins, so specific intents come before broad ones
INTENT_ORDER = [
    ("comparison", r"\bcompar|difference|\bvs\b|versus|अंतर|फरक|तुलना"),
    ("refund", "refund"), ("discount", "discount"), ("privacy", "privacy"),
    ("fee", "fee"), ("salary", "salary"), ("placement", "placement|job"),
    ("demo", "demo"), ("certificate", "certificate"), ("batch", "batch"), ("trainer", "trainer"),
    ("duration", "duration"), ("syllabus", "syllabus"), ("contact", "contact"), ("branch", "branch"),
    ("admission", "admission"), ("mode", "online|offline"),
]


HOW_LONG = r"how long|how many (months|weeks)|kitne (mahine|din)|कितने महीने|कितना समय|किती महिने|kiti mahine"
THANKS = r"\W*(ok(ay)?\s+)?(thanks?( you)?( so much| very much)?|thank u|thx|dhanyavaad|dhanyawad|धन्यवाद|शुक्रिया|bye|goodbye|good bye|ok|okay|ठीक है)\W*"


def detect_intent(text):
    norm = " ".join(normalize(text))
    raw = text.lower()
    if re.fullmatch(THANKS, raw):
        return "thanks"
    if re.search(HOW_LONG, raw):
        return "duration"
    for name, pattern in INTENT_ORDER:
        if re.search(rf"\b({pattern})\b", norm) or (name == "comparison" and re.search(pattern, raw)):
            return name
    if re.search(r"\bbeginner|fresher|new to|i (want|would like) to learn|career|suitable|which course should|recommend|sikhna|shikaycha|सीखना|शिकायच|for my business|freelanc", raw):
        return "guidance"
    if "course" in norm.split():
        return "course"
    if re.fullmatch(r"\W*(hi|hii+|hello|hey|namaste|namaskar|नमस्ते|नमस्कार)\W*", raw):
        return "greeting"
    return "general"
