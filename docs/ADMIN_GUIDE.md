# Admin guide
First admin: `python manage.py create-admin` on the server. No default account exists. Forgotten password: `python manage.py reset-password <name>`.

```mermaid
flowchart LR
  Q[Visitor asks] --> R[Review Questions] --> W[Write verified answer] --> P[Pending] --> A[Approve] --> Live
```
- **Overview:** filters, charts, comparison range, knowledge gaps, weekly CSV, print to PDF.
- **Knowledge:** see KNOWLEDGE_BASE.md; review source conflicts and failed uploads here.
- **Questions:** search by date, language, intent, feedback, status; flag for human help; add answers. The conversation number groups turns.
- **Enquiries (editor, admin):** new, contacted, follow-up, converted, closed; delete on request.
- **Users & audit (admin):** viewer reads, editor also writes, admin also manages users.
