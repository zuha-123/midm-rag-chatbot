# Installation
1. Check what you have: `python --version`, `node --version`, `ollama --version`. Install only what is missing (Python 3.11+, Ollama).
2. Follow WINDOWS_COMMANDS.md.
3. Run `python check_models.py` (server stopped). Note response times and memory from `ollama ps`, then set `MIN_VECTOR_SIM`.
4. Load newer website text: `python manage.py crawl`, then approve in the admin panel.
5. Frontend changes: `cd frontend && npm ci && npm run build`. For live editing: `npm run dev`.
6. Tests: `pip install -r requirements-dev.txt && pytest -q tests`.

## Environment
All settings are listed in `backend/.env.example`. Never commit `.env`.
Low RAM: keep `NUM_CTX=2048`, set `OLLAMA_MAX_LOADED_MODELS=1` in Ollama's environment (saves memory, slower model switching), or `USE_VECTORS=0` to skip the embedding model.
Database: SQLite needs no setup. PostgreSQL: install `psycopg[binary]`, set `DATABASE_URL` (untested).
