# API
Public (send `X-Session` from `/api/session`, except health and session):

| Method | Path | Body |
|---|---|---|
| GET | /api/health | |
| POST | /api/session | returns token |
| POST | /api/chat | `{message, language: ""/en/hi/mr}`; server-sent events `{token}` then `{done}` |
| POST | /api/clear | |
| POST | /api/feedback | `{message_id, helpful, comment}` |
| POST | /api/enquiry | `{name, phone, email, course, branch, contact_time, consent:true}` |
| POST | /api/event/enquiry-opened | |

```bash
curl -X POST localhost:8000/api/session
curl -N -X POST localhost:8000/api/chat -H "X-Session: TOKEN" -H "Content-Type: application/json" -d '{"message":"SEO syllabus"}'
```
Admin, under `/api/admin` (cookie; `X-CSRF-Token` on writes): `login, me, logout, documents, documents/{id}, documents/{id}/status, reindex, upload, add-url, conflicts, courses, messages, messages/{id}/review, enquiries, enquiries/{id}, analytics, export.csv, users, audit`.

```mermaid
sequenceDiagram
  Browser->>API: POST /api/session
  API-->>Browser: token
  Browser->>API: POST /api/chat
  API->>Knowledge: rules or retrieval
  API-->>Browser: events, answer, sources
  Browser->>API: POST /api/feedback
```

## Added
Enquiry also accepts `request_type, education, profession, training, message`. `POST /api/request-status {reference}`.
Admin: `leads, leads.csv, leads.xlsx, leads/{id}, leads/{id}/activity, notifications, conversations, conversations/{id},
crawler, crawler/run, crawler/schedule, webhooks, webhooks/test, webhooks/retry, backups, backups/{name}, backups/{name}/verify,
config, retention, retention/run, password, errors, ai-status, summary, summary.csv, competitors, competitors/{id},
competitors/{id}/check, competitors/{id}/courses, competitor-courses/{id}, comparison, llm, llm/test, health`.
