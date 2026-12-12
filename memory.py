"""SQLite snapshots and explicitly resettable per-agent memories."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

CATEGORIES = ("fact", "opponent", "strategy", "self")


class Store:
    def __init__(self, path: str | Path):
        self.path = path
        with closing(self.connect()) as db, db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS runs (
                    id TEXT PRIMARY KEY, snapshot TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS memory (
                    run TEXT, round INTEGER, agent TEXT, category TEXT, data TEXT,
                    PRIMARY KEY (run, round, agent, category)
                );
            """)

    def connect(self):
        return sqlite3.connect(self.path)

    def save(self, run_id: str, snapshot: dict, memories=()):
        with closing(self.connect()) as db, db:
            db.execute(
                "INSERT OR REPLACE INTO runs VALUES (?, ?)",
                (run_id, json.dumps(snapshot)),
            )
            db.executemany(
                "INSERT OR IGNORE INTO memory VALUES (?, ?, ?, ?, ?)", memories
            )

    def load(self) -> dict[str, dict]:
        with closing(self.connect()) as db:
            return {
                key: json.loads(value)
                for key, value in db.execute("SELECT id, snapshot FROM runs")
            }

    def recall(self, agent: str, category: str, limit: int = 12) -> list:
        with closing(self.connect()) as db:
            rows = db.execute(
                "SELECT data FROM memory WHERE agent=? AND category=? ORDER BY rowid DESC LIMIT ?",
                (agent, category, limit),
            )
            return [json.loads(data) for (data,) in rows]

    def reset(self, agent: str, category: str | None = None):
        with closing(self.connect()) as db, db:
            if category is None:
                db.execute("DELETE FROM memory WHERE agent=?", (agent,))
            else:
                db.execute(
                    "DELETE FROM memory WHERE agent=? AND category=?", (agent, category)
                )

    def delete_all(self):
        with closing(self.connect()) as db, db:
            db.execute("DELETE FROM memory")
            db.execute("DELETE FROM runs")
        # Reclaim pages containing deleted game data.
        with closing(self.connect()) as db:
            db.execute("VACUUM")
