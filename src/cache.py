import hashlib
import os
import sqlite3
import threading


class TranslationCache:
    """Shared translation cache in the same SQLite file as the chat store.

    Keyed by mode, language pair, model, and the exact source text, so the
    same request from any chat is answered without a second API call.
    """

    def __init__(self, db_path):
        self.db_path = db_path
        self.hits = 0
        self.misses = 0
        self._lock = threading.Lock()
        directory = os.path.dirname(db_path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        with sqlite3.connect(db_path) as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, message TEXT NOT NULL)"
            )

    @staticmethod
    def make_key(mode, lang1, lang2, model, text):
        raw = "\x1f".join([mode, lang1.lower(), lang2.lower(), model, text])
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def get(self, mode, lang1, lang2, model, text):
        key = self.make_key(mode, lang1, lang2, model, text)
        with self._lock:
            with sqlite3.connect(self.db_path) as conn:
                row = conn.execute("SELECT message FROM cache WHERE key = ?", (key,)).fetchone()
            if row:
                self.hits += 1
                return row[0]
            self.misses += 1
            return None

    def put(self, mode, lang1, lang2, model, text, message):
        key = self.make_key(mode, lang1, lang2, model, text)
        with self._lock:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    "INSERT OR REPLACE INTO cache (key, message) VALUES (?, ?)", (key, message)
                )

    def size(self):
        with sqlite3.connect(self.db_path) as conn:
            return conn.execute("SELECT COUNT(*) FROM cache").fetchone()[0]
