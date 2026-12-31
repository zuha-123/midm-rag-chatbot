> Current rule: only https://midm-website-v3.vercel.app/ is used. Entries whose address is on midm.co.in are kept in the database but never retrieved; mentions of that site below are history.

# Knowledge base
| Status | Used in answers | Meaning |
|---|---|---|
| website | yes | Collected from midm.co.in, awaiting MIDM check |
| approved | yes | Confirmed by an administrator |
| pending | no | New, uploaded, crawled or edited |
| conflict / historical / failed | no | Excluded |

## Updating
1. `python manage.py crawl`, or Admin > Knowledge > Add page / Upload PDF / Add FAQ.
2. Read the entry and its note, then Approve.
3. Editing returns an entry to pending. Retiring or deleting removes it from search and vectors.
4. Built-in topic entries: edit and approve to replace the answer in all languages.
5. Course cards and comparisons come from the courses table (fee, duration and purpose editable; topics in `seed.py`). `seed.py` only loads into an empty database.

Review fees, batches and offers every month.
