# Project overview
**Purpose:** answer visitor questions about MIDM accurately, guide them to a course and to an enquiry.
**Scope:** public chat widget, admin panel, knowledge base, analytics. No automatic messaging of visitors.

## Key decision
Fees, batches, placement, refund, contacts and similar facts use fixed, sourced answers in English, Hindi and Marathi. The small local model is used only for open questions over retrieved text, because a 1.5B model can invent or mistranslate facts.

## Requirements checklist
| Area | State | Limits |
|---|---|---|
| Free stack | Done | See FREE_TECHNOLOGY_AUDIT.md for two licence cautions |
| Website research | Partial | Main pages only; read through a summarising fetch tool; no brochures/PDFs obtained |
| Ingestion (web, PDF) | Done | Live crawl not run from the build workspace |
| Hybrid retrieval | Done | Real embeddings untested; rerank only puts approved content first |
| Source priority / conflicts | Partial | Approved > website; conflicts listed from the audit, not auto-detected |
| Multilingual | Partial | Fixed answers in en/hi/mr, not reviewed by a native speaker; Hinglish is answered in Hindi script; model output untested |
| Intent, memory, follow-ups | Partial | Rule-based; remembers course, language, level, goal |
| Recommendation | Partial | Uses experience and goal only, not mode, batch or topic preference |
| Course comparison | Done | Skills/career rows are labelled general guidance |
| Chat widget | Done | Fixed answers arrive at once; only model answers stream |
| Admin, roles, CSRF, lockout, audit | Done | Password reset is by server command |
| Analytics, filters, CSV | Done | Reports: CSV or browser print to PDF |
| Question grouping, FAQ suggestions | Partial | Keyword overlap; admin writes and approves the FAQ |
| Deployment | Guide only | Not deployed; Caddy/HTTPS untested |
| PostgreSQL | Untested | |
| Load / concurrency | Not tested | Rate limits assume one server process |

## Needs MIDM administrator approval
All `website` entries, course fees and durations, the conflict list, any FAQ, lead-collection wording, retention period, embedding on midm.co.in.
