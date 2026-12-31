# Free technology audit
No paid API, subscription or card is required.

| Component | Licence |
|---|---|
| FastAPI, Pydantic, SQLAlchemy, Alembic, argon2-cffi, BeautifulSoup, pytest | MIT |
| Uvicorn, HTTPX | BSD-3-Clause |
| sqlite-vec | MIT or Apache-2.0 |
| python-multipart | Apache-2.0 |
| PyMuPDF (PDF reading) | AGPL-3.0: check its terms before offering this as a public service |
| **PyMuPDF** | **AGPL-3.0** or commercial |
| React, Vite, Tailwind, Recharts | MIT |
| Lucide | ISC |
| Ollama | MIT |
| Qwen2.5 1.5B | Apache-2.0 |
| **EmbeddingGemma** | **Gemma Terms of Use** (free, but not an open-source licence; usage restrictions apply) |

Python licences were read from installed packages on 2026-12-28; the npm production tree reported only MIT, ISC and BSD-3-Clause. Ollama and model licences are from prior knowledge: confirm on their pages before launch.

**Cautions**
- AGPL: if you offer a modified or combined service over a network you may have to publish your source. If MIDM will not accept that, replace `rag.extract_pdf` with `pypdf` (BSD).
- If Gemma terms are unacceptable, use another Ollama embedding model such as `bge-m3` (larger), then change the prefixes in `rag.embed` and recalibrate.
