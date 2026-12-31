# Deployment

## The honest position on ₹0
A reliable public setup **with the AI model**, at zero cost and with no card, was not found. Nothing was deployed or tried.

| Option (terms as reported in December 2026; check before relying on them) | Problem |
|---|---|
| Hugging Face Spaces | Docker Spaces need a paid plan; free disk is not kept |
| Oracle Cloud Always Free | Sign-up normally needs a credit card; idle machines can be reclaimed |
| Static hosting (Vercel, GitHub Pages) | Cannot run this server, database or model |
| Other free web hosts | Not verified. Typically they sleep, lose disk files, and lack memory for a model |

Sources: [free-tier check, 12 Dec 2026](https://dev.to/kongmuse/i-checked-two-viral-free-server-claims-against-the-official-docs-both-were-half-true-5cao) (third party),
[Hugging Face forum on paid Docker Spaces](https://discuss.huggingface.co/t/docker-sdk-now-marked-as-paid-when-creating-a-new-space/177580).

## What to do
**Now (free, safe): run it locally** for demonstrations and for staff. Nothing is exposed.

**Public, best option:** an always-on computer that **MIDM owns and sets aside for this** (not your personal computer),
with at least 8 GB RAM. The software is free; electricity, internet and the existing domain are not.
Ask MIDM whether such a machine exists, or whether their current hosting can run a Python service.

Without enough memory, run without a model (`USE_VECTORS=0`, no Ollama): stored answers, enquiries and the
admin panel work, and open questions are referred to a counsellor.

## Steps on the MIDM machine
Ready-made files are in `deploy/` (Caddyfile, systemd service, production settings).

1. Separate production `.env`: `COOKIE_SECURE=1`, `ALLOWED_HOSTS=assistant.midm.co.in,127.0.0.1`,
   `FRAME_ANCESTORS='self' https://midm-website-v3.vercel.app https://midm.co.in https://www.midm.co.in`
2. Run as a service: `uvicorn app.main:app --host 127.0.0.1 --port 8000 --proxy-headers`
3. HTTPS with [Caddy](https://caddyserver.com):
   ```
   assistant.midm.co.in {
       reverse_proxy 127.0.0.1:8000
   }
   ```
4. Restrict `/admin` and `/api/admin` to office addresses or a VPN.
5. Keep port 11434 (Ollama) closed to the network.
6. After MIDM approval add to the website: `<script src="https://assistant.midm.co.in/embed.js" defer></script>`
7. Schedule daily backups and copy them off the machine.

## Before launch
MIDM approves content and consent wording; `check_models.py` passes on that machine; Hindi and Marathi reviewed by a
person; several people chat at once to measure speed; a restore is tried.
