# Testing report (30 December 2026, Linux sandbox)

| Check | Result |
|---|---|
| `pytest` | 235 passed |
| Production build (`tsc` + Vite) | Passed; warns that the admin bundle is over 500 kB |
| `pip-audit`, `npm audit` | No known vulnerabilities |
| Upload, approve, retrieve, delete: PDF, DOC, DOCX, XLSX, XLS, CSV, JSON, TXT | Passed on a live server |
| Upgrade of a database created by the previous code | Row counts unchanged |
| Widget embedded cross-origin, Chromium, 1280px and 375px | Chat, feedback, Marathi enquiry, open/close passed |
| Admin tabs in Chromium | All open; the only console error is the expected 401 before sign-in |
| 25 simultaneous chats, stored answers, no model | Answered or rate-limited, max about 110 ms |
| Backup and test restore | Passed |
| Ollama HTTP protocol: streaming, modes, embeddings, invented-fee blocking | Passed **against a test double, not a model** |

Not tested: real LLM and embeddings, live website crawl, the MIDM website, Windows, public deployment,
independent security review.
