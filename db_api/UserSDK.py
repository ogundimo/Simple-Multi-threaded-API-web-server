import sqlite3
from typing import Optional
from user import User


class UsersDB:
    def __init__(self, db_path: str = "users.db") -> None:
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
                CREATE TABLE IF NOT EXISTS users (
                    id       INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    password TEXT NOT NULL
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_users_username ON users(username)")

    def add_user(self, u: User) -> Optional[User]:
        """
        Returns User with id filled in.
        If username already exists, return None (you can choose status codes in server).
        """
        try:
            with self._connect() as conn:
                cur = conn.execute(
                    "INSERT INTO users(username, password) VALUES (?, ?)",
                    (u.user, u.password),
                )
                u.id = int(cur.lastrowid)
                return u
        except sqlite3.IntegrityError:
            return None

    def get_user_by_username(self, username: str) -> Optional[User]:
        with self._connect() as conn:
            cur = conn.execute(
                "SELECT id, username, password FROM users WHERE username = ?",
                (username,),
            )
            row = cur.fetchone()

        if not row:
            return None
        return User(user=row[1], password=row[2], id=row[0])
