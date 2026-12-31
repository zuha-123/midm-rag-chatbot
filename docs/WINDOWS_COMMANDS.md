# Windows PowerShell commands

Needed: Python 3.11+ (64-bit), [Ollama](https://ollama.com/download). Node 22 only to change the frontend.
LibreOffice only for old `.doc` uploads. These scripts have **not been run on Windows**.

## Upgrade an existing copy
Stop the server (Ctrl+C), then:
```powershell
Copy-Item -Recurse C:\path\to\midm-assistant C:\path\to\midm-assistant-before-upgrade
Expand-Archive .\midm-assistant-final.zip -DestinationPath .\midm-new
Copy-Item -Recurse -Force .\midm-new\midm-assistant\* C:\path\to\midm-assistant\
cd C:\path\to\midm-assistant
powershell -ExecutionPolicy Bypass -File .\setup.ps1
powershell -ExecutionPolicy Bypass -File .\start.ps1
```
The zip has no `.env` and no `data`, so neither is overwritten. Admins must sign in again.
If you set `DATABASE_URL` or `DATA_DIR` as a Windows environment variable, rename it to `MIDM_DATABASE_URL` / `MIDM_DATA_DIR`
(values inside `backend\.env` keep working).

## New install
```powershell
cd midm-assistant
powershell -ExecutionPolicy Bypass -File .\setup.ps1
cd backend; .\.venv\Scripts\python.exe manage.py create-admin; cd ..
powershell -ExecutionPolicy Bypass -File .\start.ps1
```
Chat: http://127.0.0.1:8000 — Admin: http://127.0.0.1:8000/admin

## Check the real AI models
```powershell
cd backend
.\.venv\Scripts\python.exe check_models.py
notepad model_report.txt
```

## Other
```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe manage.py backup
.\.venv\Scripts\python.exe manage.py verify-backup data\backups\backup-YYYYMMDD-HHMMSS.db
.\.venv\Scripts\python.exe manage.py reset-password
cd ..\frontend; npm ci; npm run build
```
