import sqlite3
import uuid
from contextlib import closing
from pathlib import Path
from config import ROOT, DB_PATH

# 设置数据库保存位置
DATA_DIR = ROOT / "data"


def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(DB_PATH)) as conn, conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS study_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                study_date TEXT NOT NULL,
                module TEXT NOT NULL,
                duration_seconds INTEGER DEFAULT 0,
                completed INTEGER DEFAULT 0,
                score REAL
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS vocabulary (
                word TEXT PRIMARY KEY,
                mastered INTEGER DEFAULT 0,
                review_count INTEGER DEFAULT 0,
                last_review TEXT
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS app_state (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        """)

        # Additive migrations preserve all original records.
        conn.execute("""CREATE TABLE IF NOT EXISTS state_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT, revision INTEGER NOT NULL,
            state TEXT NOT NULL, reason TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS browser_imports (
            fingerprint TEXT PRIMARY KEY, original_state TEXT NOT NULL,
            skipped_fields INTEGER NOT NULL,
            created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
        )""")
        conn.execute("INSERT OR IGNORE INTO app_state(key,value) VALUES ('server-id',?)",
                     (str(uuid.uuid4()),))

    print("学习数据库已就绪（保留原记录）")
    print("数据库位置：", DB_PATH)


if __name__ == "__main__":
    init_db()
