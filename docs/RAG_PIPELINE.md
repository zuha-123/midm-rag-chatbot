# RAG pipeline
```mermaid
flowchart TD
  S[Web page / PDF / FAQ] --> E[Extract + clean] --> I[Drop instruction-like lines] --> U[Exact duplicate check]
  U --> K[Chunk ~700 chars by heading] --> Ap{website or approved?}
  Ap -->|no| X[Stored, never retrieved]
  Ap -->|yes| V[Embed into sqlite-vec]
  Q[Question] --> L[Language, intent, course] --> T{Known topic?}
  T -->|yes| Fx[Fixed sourced answer / course card]
  T -->|no| H[BM25 + vector, rank fusion, thresholds, dedupe]
  H -->|weak| Fb[Contact MIDM]
  H -->|confident| G[Ollama with data tags] --> Ch{NOT_FOUND or unknown number?}
  Ch -->|yes| Fb
  Ch -->|no| An[Answer + sources]
  V --> H
```
- Order: admin FAQ, then greeting/comparison/guidance/topic answers, then retrieval.
- Confidence: share of question keywords found, or vector similarity (`MIN_KEYWORD_COVERAGE`, `MIN_VECTOR_SIM`). Calibrate with `check_models.py`.
- The number check catches invented figures only. Invented words are still possible, so review low-confidence and unhelpful answers.
- Model tokens are shown while streaming; a rejected answer is replaced at the end. To avoid showing unchecked text, buffer in `main.ask`.
- Chunk metadata (ID, title, URL, page, heading, language, status, dates) comes from the chunk and its document.
