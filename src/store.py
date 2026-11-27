import json
import os
import sqlite3
import threading


class ChatStore:
    """Per-chat state in one SQLite file.

    Each chat's state is a JSON document in the chats table, so concurrent
    chats never rewrite each other's files. Writes are single-row upserts.
    """

    def __init__(self, db_path, default_model):
        self.db_path = db_path
        self.default_model = default_model
        self._lock = threading.Lock()
        directory = os.path.dirname(db_path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        with self._connect() as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS chats (chat_id TEXT PRIMARY KEY, data TEXT NOT NULL)"
            )

    def _connect(self):
        return sqlite3.connect(self.db_path)

    def get(self, chat_id):
        with self._lock:
            with self._connect() as conn:
                row = conn.execute(
                    "SELECT data FROM chats WHERE chat_id = ?", (str(chat_id),)
                ).fetchone()
            data = json.loads(row[0]) if row else {}
            data.setdefault("model", self.default_model)
            data.setdefault("translations_count", 0)
            data.setdefault("recent_pairs", [])
            return data

    def save(self, chat_id, data):
        with self._lock:
            with self._connect() as conn:
                conn.execute(
                    "INSERT INTO chats (chat_id, data) VALUES (?, ?) "
                    "ON CONFLICT(chat_id) DO UPDATE SET data = excluded.data",
                    (str(chat_id), json.dumps(data, ensure_ascii=False)),
                )

    def update(self, chat_id, **changes):
        data = self.get(chat_id)
        for key, value in changes.items():
            if value is None:
                data.pop(key, None)
            else:
                data[key] = value
        self.save(chat_id, data)
        return data

    def remember_pair(self, chat_id, lang1, lang2):
        data = self.get(chat_id)
        pair = [lang1, lang2]
        recent = [p for p in data.get("recent_pairs", []) if p != pair]
        data["recent_pairs"] = [pair] + recent[:3]
        self.save(chat_id, data)
        return data["recent_pairs"]

    def stats(self):
        with self._lock:
            with self._connect() as conn:
                rows = conn.execute("SELECT data FROM chats").fetchall()
        total_translations = 0
        for (raw,) in rows:
            try:
                total_translations += json.loads(raw).get("translations_count", 0)
            except ValueError:
                pass
        return {"chats": len(rows), "translations": total_translations}
