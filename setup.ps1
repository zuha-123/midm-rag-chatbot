# First-time setup or upgrade. Safe to run again: never overwrites .env or deletes data.
$ErrorActionPreference = "Stop"
Set-Location "$PSScriptRoot\backend"
function Check { if ($LASTEXITCODE -ne 0) { throw "The last command failed. See the message above." } }
if (-not (Test-Path .venv)) { python -m venv .venv; Check }
.\.venv\Scripts\python.exe -m pip install -r requirements.txt; Check
if (-not (Test-Path .env)) { Copy-Item .env.example .env; Write-Host "Created backend\.env" }
if (Test-Path data\midm.db) { .\.venv\Scripts\python.exe manage.py backup; Check }
.\.venv\Scripts\python.exe manage.py init; Check
if (Get-Command ollama -ErrorAction SilentlyContinue) {
    $models = .\.venv\Scripts\python.exe -c "from app import config; print(config.GEN_MODEL); print(config.EMBED_MODEL)"; Check
    ollama pull $models[0]; Check
    ollama pull $models[1]; Check
    .\.venv\Scripts\python.exe manage.py reindex; Check
} else {
    Write-Warning "Ollama not found. Install it from https://ollama.com/download and run setup.ps1 again."
}
Write-Host "Done. New install: run  backend\.venv\Scripts\python.exe backend\manage.py create-admin"
