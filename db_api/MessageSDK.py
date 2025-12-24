# messages_db.py
import sqlite3
import time
from typing import List
from message import Message


class MessagesDB:
    def __init__(self, db_path: str = "messages.db") -> None:
        self.db_path = db_path
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA journal_mode = WAL")
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS messages (
                    id     INTEGER PRIMARY KEY AUTOINCREMENT,
                    time   INTEGER NOT NULL,
                    author TEXT    NOT NULL,
                    msg    TEXT    NOT NULL
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_messages_time ON messages(time)")

    def add_message(self, m: Message) -> Message:
        """
        Inserts message, returns same message with id filled in.
        (Also fills time if missing.)
        """
        if m.time is None:
            m.time = time.time_ns()

        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO messages(time, author, msg) VALUES(?, ?, ?)",
                (m.time, m.author, m.msg),
            )
            m.id = int(cur.lastrowid)
        return m

    def get_messages(self, limit: int = 50) -> List[Message]:
        with self._connect() as conn:
            cur = conn.execute(
                "SELECT id, time, author, msg FROM messages ORDER BY time DESC LIMIT ?",
                (limit,),
            )
            rows = cur.fetchall()

        return [Message(id=row[0], time=row[1], author=row[2], msg=row[3]) for row in rows]

    def delete_message(self, msg_id: int) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM messages WHERE id = ?", (msg_id,))
            return cur.rowcount > 0