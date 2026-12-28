"""Banco de dados: SQLite no computador e Postgres (por exemplo, Neon) em produção.

As consultas são escritas com "?" e convertidas para "%s" quando o banco é Postgres.
Só a biblioteca padrão é necessária para o SQLite; o psycopg só é importado com Postgres.
"""
from __future__ import annotations

import os
import sqlite3
import threading
from pathlib import Path

DEFAULT_SQLITE = Path(__file__).resolve().parents[1] / "data" / "prosa.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id {pk}, email TEXT UNIQUE NOT NULL, name TEXT NOT NULL, pw_hash TEXT NOT NULL,
  level TEXT, created_at {real} NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
  token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL, expires_at {real} NOT NULL
);
CREATE TABLE IF NOT EXISTS conversations (
  id {pk}, user_id INTEGER NOT NULL, scenario TEXT NOT NULL, level TEXT,
  started_at {real} NOT NULL, ended_at {real}, goals TEXT DEFAULT '[]'
);
CREATE TABLE IF NOT EXISTS messages (
  id {pk}, conversation_id INTEGER NOT NULL, user_id INTEGER NOT NULL, role TEXT NOT NULL,
  text TEXT NOT NULL, extra TEXT, spoken INTEGER DEFAULT 0, created_at {real} NOT NULL
);
CREATE TABLE IF NOT EXISTS mistakes (
  id {pk}, user_id INTEGER NOT NULL, kind TEXT NOT NULL, sentence TEXT NOT NULL, corrected TEXT NOT NULL,
  wrong TEXT, right_ TEXT, why TEXT, box INTEGER DEFAULT 1, due_at {real} NOT NULL, created_at {real} NOT NULL
);
CREATE TABLE IF NOT EXISTS vocab (
  id {pk}, user_id INTEGER NOT NULL, word TEXT NOT NULL, meaning TEXT, example TEXT,
  box INTEGER DEFAULT 1, due_at {real} NOT NULL, created_at {real} NOT NULL, UNIQUE (user_id, word)
);
CREATE TABLE IF NOT EXISTS placements (
  id {pk}, user_id INTEGER NOT NULL, level TEXT NOT NULL, score INTEGER NOT NULL, detail TEXT, created_at {real} NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_messages_user ON messages (user_id, created_at);
CREATE INDEX IF NOT EXISTS ix_mistakes_due ON mistakes (user_id, due_at);
CREATE INDEX IF NOT EXISTS ix_vocab_due ON vocab (user_id, due_at);
"""


class SemBanco(RuntimeError):
    pass


class DB:
    def __init__(self, url: str | None = None):
        url = os.getenv("DATABASE_URL", "") if url is None else url
        self.pg = url.startswith(("postgres://", "postgresql://"))
        self.url = url
        if not self.pg and os.getenv("VERCEL"):  # lá o disco não guarda nada
            raise SemBanco("O site está sem banco de dados. Falta definir DATABASE_URL na Vercel.")
        if not self.pg:
            path = url[len("sqlite:///"):] if url.startswith("sqlite:///") else (url or str(DEFAULT_SQLITE))
            self.path = path
            if path != ":memory:":
                Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._local = threading.local()
        self._memory_conn = None
        self.init()

    # ---------------------------------------------------------------- conexão
    def _connect(self):
        if self.pg:
            import psycopg
            from psycopg.rows import dict_row
            # sem comandos preparados: funciona também com o endereço "pooler" do Neon
            return psycopg.connect(self.url, row_factory=dict_row, autocommit=True, connect_timeout=15, prepare_threshold=None)
        if self.path == ":memory:":
            if self._memory_conn is None:
                self._memory_conn = sqlite3.connect(":memory:", check_same_thread=False, isolation_level=None)
                self._memory_conn.row_factory = sqlite3.Row
            return self._memory_conn
        conn = sqlite3.connect(self.path, check_same_thread=False, isolation_level=None, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    def _conn(self):
        conn = getattr(self._local, "conn", None)
        if conn is None:
            conn = self._local.conn = self._connect()
        return conn

    def _sql(self, sql: str) -> str:
        return sql.replace("?", "%s") if self.pg else sql

    def _run(self, sql: str, params=()):
        try:
            cur = self._conn().cursor()
            cur.execute(self._sql(sql), tuple(params))
            return cur
        except Exception:
            # conexão do Postgres pode cair (servidor gratuito dorme): reconecta uma vez
            if not self.pg:
                raise
            self._local.conn = None
            cur = self._conn().cursor()
            cur.execute(self._sql(sql), tuple(params))
            return cur

    # ---------------------------------------------------------------- API
    def init(self):
        pk = "SERIAL PRIMARY KEY" if self.pg else "INTEGER PRIMARY KEY AUTOINCREMENT"
        real = "DOUBLE PRECISION" if self.pg else "REAL"
        if self.pg:  # tudo em uma ida ao banco: a função acorda mais rápido
            self._conn().execute(SCHEMA.format(pk=pk, real=real))
            return
        for stmt in SCHEMA.format(pk=pk, real=real).split(";"):
            if stmt.strip():
                self._run(stmt)

    def all(self, sql: str, params=()) -> list[dict]:
        cur = self._run(sql, params)
        return [dict(r) for r in cur.fetchall()]

    def one(self, sql: str, params=()) -> dict | None:
        rows = self.all(sql, params)
        return rows[0] if rows else None

    def insert(self, sql: str, params=()) -> int:
        """INSERT que devolve o id criado (RETURNING funciona no SQLite 3.35+ e no Postgres)."""
        cur = self._run(sql + " RETURNING id", params)
        row = cur.fetchone()
        return int(row["id"] if isinstance(row, dict) or hasattr(row, "keys") else row[0])

    def run(self, sql: str, params=()) -> int:
        return self._run(sql, params).rowcount

    @property
    def kind(self) -> str:
        return "postgres" if self.pg else "sqlite"
