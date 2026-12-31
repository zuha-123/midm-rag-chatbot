import os
import sys
import tempfile
from pathlib import Path

os.environ["MIDM_ENV_FILE"] = ""             # never read the real .env
os.environ["MIDM_DATA_DIR"] = tempfile.mkdtemp()
os.environ.pop("MIDM_DATABASE_URL", None)
os.environ["USE_VECTORS"] = "0"          # tests run without Ollama
os.environ["OLLAMA_URL"] = "http://127.0.0.1:9"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
