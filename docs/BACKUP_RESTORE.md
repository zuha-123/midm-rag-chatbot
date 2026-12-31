# Backup and restore

A backup is one SQLite file holding documents, leads, consent records, chats, settings and password hashes.
Treat it as private. `.env` is not included: keep your own copy. Vector data is rebuilt with `reindex`.

## Make and check a backup
Admin > Backup and restore > **Create backup now**, then **Test restore** (restores into a temporary database
and checks it; the live database is untouched). Command line: `manage.py backup`, `manage.py verify-backup <file>`.
Copy backups to another drive: a backup on the same disk does not survive a disk failure.
Backups are not scheduled automatically and old ones are not removed. Use Windows Task Scheduler to run
`manage.py backup` daily.

## Restore
1. Stop the server.
2. `.\.venv\Scripts\python.exe manage.py restore data\backups\backup-....db`
   The file is checked first, and the current database is saved as a new backup.
3. `.\.venv\Scripts\python.exe manage.py reindex`, then start the server.

Records created after the chosen backup are not in the restored database (they remain in the safety copy).
PostgreSQL is not covered: use `pg_dump` and `pg_restore`.
