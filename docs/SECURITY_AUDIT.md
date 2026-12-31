# Security check, 30 December 2026
A review by the developer with automated tests. **Not** an independent audit or penetration test: the separate
reviewer that was started stopped at a usage limit before reporting.

## Fixed in this version
- ChromaDB and orjson advisories: no patched version existed, so ChromaDB was replaced by `sqlite-vec`, which also removes orjson.
  `pip-audit -r requirements.txt`: no known vulnerabilities (29 Dec 2026). `npm audit`: none reported.
- Streaming could show an invented number for a moment before replacing it. Output is now checked before it is shown,
  including links and e-mail addresses.
- Retention never ran until the computer had been on for a day, and could delete a long-standing lead closed recently.
- A redirect to a non-web address crashed the competitor check.
- Added: `form-action`, `Permissions-Policy`, `X-Frame-Options` on admin, HSTS with secure cookies, optional `ALLOWED_HOSTS`.

## In place (mostly covered by tests)
Argon2 passwords; server-side sessions; HttpOnly SameSite=Strict cookie; CSRF token; roles; login lockout and rate limits;
SQLAlchemy parameterised queries; React escaping; CSP; no CORS headers; upload type, content and size checks;
crawler limited to the MIDM hosts over HTTPS; competitor fetch refuses private addresses and connects to the checked address;
backup names validated; CSV/Excel formula protection; signed webhooks without personal data; audit log.

## Open risks
- Database, backups and vector file are not encrypted. Use disk encryption and restrict file access.
- Uploaded PDF, Office and `.doc` files are parsed by this computer (LibreOffice for `.doc`). Upload only trusted files.
- Prompt-injection filters are pattern based. The number and link check does not catch a wrong statement made only in words.
- Masking covers phone numbers and e-mail addresses in chats, not names.
- Rate limits are per process and reset on restart. Behind a proxy use `--proxy-headers`.
- A repeated enquiry answers "already received", which confirms that a number has a waiting request (rate limited).
- Proxy, TLS and host settings have not been tried on real hosting.
- Ask a qualified adviser about your obligations under Indian data protection law (DPDP Act) before collecting real data.

## 30 December 2026
- Storage settings no longer inherit machine-wide `DATABASE_URL`/`DATA_DIR`; admin cookie is now MIDM-specific.
- Crawling and retrieval limited to the new website.
- Visitor text can no longer close the prompt's data tags; rate-limit memory is bounded; blank phone numbers are refused.
