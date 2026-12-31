"""All settings come from environment variables (or backend/.env)."""
import os
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
ENV_FILE = os.getenv("MIDM_ENV_FILE", str(BASE / ".env"))  # empty = read no file (tests)
_file = {}
if ENV_FILE and Path(ENV_FILE).exists():
    for line in Path(ENV_FILE).read_text(encoding="utf-8-sig").splitlines():  # -sig: Notepad adds a BOM
        if line.strip() and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            _file[k.strip()] = v.strip()
            os.environ.setdefault(k.strip(), v.strip())


def own(name, default):
    """Storage settings come only from MIDM_<name> or MIDM's own .env, so a DATABASE_URL or DATA_DIR
    set machine-wide for another project (for example Gigante) can never be picked up."""
    return os.getenv(f"MIDM_{name}") or _file.get(name) or str(default)


def env(name, default):
    return os.getenv(name, str(default))


DATA_DIR = Path(own("DATA_DIR", BASE / "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DATABASE_URL = own("DATABASE_URL", f"sqlite:///{DATA_DIR/'midm.db'}")
OLLAMA_URL = env("OLLAMA_URL", "http://127.0.0.1:11434")
GEN_MODEL = env("GEN_MODEL", "qwen2.5:1.5b")
EMBED_MODEL = env("EMBED_MODEL", "embeddinggemma")
USE_VECTORS = env("USE_VECTORS", "1") == "1"
NUM_CTX = int(env("NUM_CTX", 2048))
NUM_PREDICT = int(env("NUM_PREDICT", 300))
TOP_K = int(env("TOP_K", 4))
MIN_KEYWORD_COVERAGE = float(env("MIN_KEYWORD_COVERAGE", 0.5))
MIN_VECTOR_SIM = float(env("MIN_VECTOR_SIM", 0.45))
ALLOW_LLM_INDIC = env("ALLOW_LLM_INDIC", "0") == "1"
COOKIE_SECURE = env("COOKIE_SECURE", "0") == "1"
SESSION_HOURS = int(env("SESSION_HOURS", 8))
FRAME_ANCESTORS = env("FRAME_ANCESTORS", "'self' https://midm.co.in https://www.midm.co.in https://midm-website-v3.vercel.app")
MAX_UPLOAD_MB = int(env("MAX_UPLOAD_MB", 8))
MAX_PDF_PAGES = int(env("MAX_PDF_PAGES", 100))
# The only website whose content the chatbot may use.
ALLOWED_INGEST_HOSTS = {"midm-website-v3.vercel.app"}
EXCLUDED_SOURCE_HOSTS = {"midm.co.in", "www.midm.co.in"}  # older entries stay in the database but are not used

WEBHOOK_URL = env("WEBHOOK_URL", "")
WEBHOOK_SECRET = env("WEBHOOK_SECRET", "")

SMTP_HOST = env("SMTP_HOST", "")
SMTP_PORT = int(env("SMTP_PORT", 587))
SMTP_USER = env("SMTP_USER", "")
SMTP_PASSWORD = env("SMTP_PASSWORD", "")
NOTIFY_EMAIL = env("NOTIFY_EMAIL", "")
ALLOWED_HOSTS = [h.strip() for h in env("ALLOWED_HOSTS", "").split(",") if h.strip()]
