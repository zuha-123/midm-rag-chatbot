# Database
```mermaid
erDiagram
  roles ||--o{ admin_users : has
  admin_users ||--o{ admin_sessions : owns
  documents ||--o{ document_chunks : contains
  visitor_sessions ||--o{ conversations : starts
  conversations ||--o{ messages : holds
  messages ||--o| user_feedback : receives
```
Also: `courses`, `enquiries`, `kb_versions` (log of index changes, not content snapshots), `audit_logs`, `analytics_events`, `system_settings` (reserved; settings are in `.env`).
FAQs are `documents` with kind `faq`. A message row holds one question and its answer. Columns and indexes: `backend/app/db.py`.

Migrations: the app creates missing tables on start. For schema changes use `alembic revision --autogenerate` and `alembic upgrade head`. On a database the app already created, run `alembic stamp head` once first.

Backup: `python manage.py backup`. Restore: stop the server, `python manage.py restore <file>`, then `reindex`. Copy backups off the machine; they contain enquiry data.

## Added (new tables only)
`request_states, request_events, consent_log, crawl_runs, competitors, competitor_courses`.
Vectors are in a separate file, `data/vectors.db`, and can be rebuilt with `reindex`.
