# Troubleshooting
| Problem | Fix |
|---|---|
| Open questions always say "contact MIDM" | Admin > AI settings > Test saved models. Start Ollama; check `ollama list` |
| `reindex` says keyword-only | Embedding model missing or Ollama stopped |
| `enable_load_extension` error | Use 64-bit Python from python.org |
| Very slow or out of memory | Close other apps; `USE_VECTORS=0`; lower the answer length in AI settings |
| `.doc` upload fails | Install LibreOffice, or set `SOFFICE_PATH`, or save as `.docx` |
| Crawl run shows failed | Open Details: robots.txt, network or page type |
| Crawled pages are not used by the chatbot | Approve them under Knowledge |
| Scheduled crawl did not run | It runs only while the server is running |
| Admin login loops | `COOKIE_SECURE=1` needs HTTPS |
| Account locked | Wait, or `manage.py reset-password` |
| 429 errors | Rate limit; wait a minute |
| 400 "Invalid host header" | Add the name to `ALLOWED_HOSTS` |
| Widget blocked on the website | Add the site to `FRAME_ANCESTORS`; check that site's own CSP |
| Page not found at / | Build the frontend so `frontend/dist` exists |

## Webhooks
Set `WEBHOOK_URL` (https, or localhost) and `WEBHOOK_SECRET` (32+ characters), restart, then Admin > Webhooks > Send test event.
`tools/webhook_receiver.py` shows how to check the signature, reject old requests and ignore repeats.
Failed deliveries are retried up to 8 times and survive a restart.

## E-mail notices
Set the `SMTP_*` values and `NOTIFY_EMAIL`. Only the request type and number are sent. Not tested with a real mail server.
