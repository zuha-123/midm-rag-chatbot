# Requirements checklist
**Done** = built and tested here. **Untested** = built, but the real thing could not be run. **Partial** / **Blocked** as noted.

| § | Requirement | Status | Note |
|---|---|---|---|
| 1 | Inspect project, checklist | Done | |
| 2 | Ollama integration, streaming, Quick, Thinking | Untested | No Ollama here |
| 2 | Model and embedding settings in admin | Done | URL stays in `.env` on purpose |
| 2 | Vector database, hybrid search | Untested | sqlite-vec tested with stand-in vectors |
| 2 | Accuracy of retrieval | Blocked | Needs real embeddings |
| 2 | Memory, follow-ups, sources, unknown answers | Done | Rule based; model use untested |
| 2 | English, Hindi, Marathi, Hinglish | Partial | Stored answers only; Hinglish replies in Devanagari |
| 2 | No invented facts | Partial | Numbers, links and e-mails checked; words are not |
| 3 | All 8 file types, URL, manual text | Done | URL fetch tested with stand-ins |
| 3 | Multiple upload, validation, preview, edit, delete, re-index, duplicates, status, errors, approval | Done | |
| 3 | Crawl history, scheduled crawling | Done | Live run untested |
| 4 | Audit both websites | Partial | midm.co.in pages read; v3 not re-opened |
| 4 | Extract facts, handle conflicts | Partial | Existing stored facts; needs MIDM approval |
| 5 | Enquiry fields, consent records, duplicates, validation | Done | Storage not encrypted |
| 6 | Search, filters, sort, pages, details, statuses, notes, follow-ups, history, CSV, Excel | Done | |
| 7 | Counselling and callbacks, completion, conversations, student status | Done | |
| 8 | Talk to a person, support management | Done | |
| 8 | Free notifications | Partial | In-panel done; browser pop-up and e-mail untested |
| 9 | Five event types, signing, history, retries, duplicate protection, errors | Done | Outgoing only |
| 10 | All 16 admin sections | Done | |
| 11 | Competitor research | Untested | Not tried on real sites |
| 12 | Widget: responsive, streaming, modes, sessions, errors, domain limits | Untested on MIDM site | Tested from a local second origin |
| 13 | Analytics, date filters, exports, health | Done | |
| 14 | Security fixes, dependencies, audit log, retention | Partial | No independent review |
| 15 | Backup and restore on a separate database | Done | |
| 16 | ₹0 deployment plan | Done (plan) | Free public hosting with AI: Blocked |
| 17 | Full testing | Partial | See TESTING_REPORT.md |
| 18 | Preserve data and routes | Done | No existing table changed |
| 19 | Zip and documents | Done | |
| 20 | Production ready | **No** | |
