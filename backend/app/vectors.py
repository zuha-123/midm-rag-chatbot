"""Vector store: the sqlite-vec extension in its own SQLite file (data/vectors.db).

Rows are keyed by a hash of (embedding model + text), so an edited or deleted chunk can never
match an old vector, and re-indexing only embeds what is new.
"""
import hashlib
import sqlite3
import struct
from contextlib import contextmanager

from . import config


def key(model, text):
    return hashlib.sha256(f"{model}\x00{text}".encode()).hexdigest()


@contextmanager
def _db():
    import sqlite_vec
    con = sqlite3.connect(config.DATA_DIR / "vectors.db", timeout=15)
    try:
        con.enable_load_extension(True)
        sqlite_vec.load(con)
        con.enable_load_extension(False)
        con.execute("CREATE TABLE IF NOT EXISTS vectors(key TEXT PRIMARY KEY, embedding BLOB NOT NULL)")
        with con:
            yield con
    finally:
        con.close()


def _blob(vector):
    return struct.pack(f"{len(vector)}f", *vector)


def keys():
    with _db() as con:
        return {row[0] for row in con.execute("SELECT key FROM vectors")}


def add(items):
    with _db() as con:
        con.executemany("INSERT OR REPLACE INTO vectors VALUES (?, ?)", [(k, _blob(v)) for k, v in items])


def keep_only(wanted):
    stale = keys() - set(wanted)
    with _db() as con:
        con.executemany("DELETE FROM vectors WHERE key = ?", [(k,) for k in stale])


def count():
    return len(keys())


def similarities(query_vector, wanted):
    """{key: cosine similarity} for the wanted keys. Exact search: the knowledge base is small."""
    blob, wanted = _blob(query_vector), set(wanted)
    with _db() as con:
        rows = con.execute("SELECT key, vec_distance_cosine(embedding, ?) FROM vectors WHERE length(embedding) = ?",
                           (blob, len(blob))).fetchall()
    return {k: 1 - d for k, d in rows if k in wanted and d is not None}
