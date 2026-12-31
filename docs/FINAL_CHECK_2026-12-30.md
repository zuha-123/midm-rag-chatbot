# Final check, 30 December 2026
- Changed: human-escalation phrases, instalments and minimum age (en/hi/mr/Hinglish), setup.ps1 reads model names from .env.
- Source for the added facts: https://midm.co.in/ and https://midm.co.in/refund-policy/ (MIDM should confirm).
- Run on Linux: pytest, pip-audit, npm audit, frontend build (before the backend edits; frontend unchanged), live HTTP check without Ollama.
- NOT run: real Ollama models and embeddings, Windows scripts, public deployment, widget on the real website.
