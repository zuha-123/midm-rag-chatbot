"""SQLite backup and verification. The live database is never written by these functions."""
import re
import shutil
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from . import config, db

NAME = re.compile(r"backup-\d{8}-\d{6}(-\d+)?\.db")


def database_path():
    if not config.DATABASE_URL.startswith("sqlite:///"):
        raise ValueError("Built-in backup covers SQLite only. For PostgreSQL use pg_dump and pg_restore.")
    return Path(config.DATABASE_URL.removeprefix("sqlite:///"))


def folder():
    path = config.DATA_DIR / "backups"
    path.mkdir(exist_ok=True)
    return path


def create():
    stamp, n = f"{db.now():%Y%m%d-%H%M%S}", 1
    out = folder() / f"backup-{stamp}.db"
    while out.exists():
        n += 1
        out = folder() / f"backup-{stamp}-{n}.db"
    with closing(sqlite3.connect(database_path())) as src, closing(sqlite3.connect(out)) as dst:
        src.backup(dst)
    return out


def listing():
    return [{"name": p.name, "size_kb": round(p.stat().st_size / 1024), "created": p.name[7:22]}
            for p in sorted(folder().glob("backup-*.db"), reverse=True)]


def find(name):
    path = folder() / name
    if not NAME.fullmatch(name) or not path.is_file():
        raise ValueError("No such backup")
    return path


def verify(path):
    """Restore into a separate temporary database and check it. Returns row counts."""
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "restore-test.db"
        shutil.copy(path, copy)
        with closing(sqlite3.connect(copy)) as con:
            try:
                if con.execute("PRAGMA integrity_check").fetchone() != ("ok",):
                    raise ValueError("Backup failed the integrity check")
                tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")]
                if not {"admin_users", "documents", "enquiries"} <= set(tables):
                    raise ValueError("This is not a MIDM assistant database")
                return {t: con.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0] for t in sorted(tables)}
            except sqlite3.DatabaseError:
                raise ValueError("The file is not a readable database")


def restore(path):
    """Command line only, with the server stopped. Keeps a copy of the current database first."""
    verify(path)
    target = database_path()
    safety = create() if target.exists() else None
    for suffix in ("-wal", "-shm"):
        Path(str(target) + suffix).unlink(missing_ok=True)
    shutil.copy(path, target)
    return safety
