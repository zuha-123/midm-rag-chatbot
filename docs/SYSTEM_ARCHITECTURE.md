# Architecture
```mermaid
flowchart LR
  V[Visitor widget] -->|HTTPS| P[Reverse proxy]
  A[Admin panel] -->|cookie + CSRF| P
  P --> F[FastAPI]
  F --> N[Language + intent rules]
  F --> D[(SQLite / PostgreSQL)]
  F --> C[(sqlite-vec)]
  F -->|localhost only| O[Ollama]
```
## Folder structure
```
backend/
  app/        config, db, nlu, seed, rag, chat, security, admin, main
  migrations/ Alembic
  tests/      conftest, questions, test_app
  manage.py   admin setup, crawl, reindex, backup, restore, purge
  check_models.py
frontend/
  src/        main.tsx (widget), admin.tsx, Markdown.tsx, style.css
  public/     embed.js
  dist/       prebuilt site served by FastAPI
docs/
```
## Replaceable parts
Models: `.env`. Model server: `rag.embed` / `rag.generate`. Vector store: `rag.collection` / `reindex` / `retrieve`. Database: `DATABASE_URL`.
