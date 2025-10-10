import os
import asyncio
import sqlite3
from contextlib import asynccontextmanager
from typing import AsyncIterator, Dict, Any

import aiosqlite

from app.core.config import settings

# Fix Windows event loop issue
if os.name == 'nt':  # Windows
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


def _get_database_path() -> str:
    """Get SQLite database path from environment"""
    database_url = settings.database_url or os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("Database configuration missing: set DATABASE_URL")
    
    # Extract path from sqlite:///path format
    if database_url.startswith("sqlite:///"):
        return database_url[10:]  # Remove "sqlite:///"
    elif database_url.startswith("sqlite://"):
        return database_url[9:]   # Remove "sqlite://"
    else:
        return database_url


class AsyncCursor:
    """Wrapper to make aiosqlite cursor compatible with psycopg-style usage"""
    def __init__(self, cursor: aiosqlite.Cursor, connection: aiosqlite.Connection):
        self._cursor = cursor
        self.connection = AsyncConnection(connection)
    
    async def execute(self, query: str, params=None):
        # Convert PostgreSQL-style placeholders (%s) to SQLite-style (?)
        sqlite_query = query.replace('%s', '?')
        if params:
            await self._cursor.execute(sqlite_query, params)
        else:
            await self._cursor.execute(sqlite_query)
    
    async def fetchone(self) -> Dict[str, Any] | None:
        row = await self._cursor.fetchone()
        if row is None:
            return None
        # Convert row to dict using column names
        columns = [description[0] for description in self._cursor.description]
        return dict(zip(columns, row))
    
    async def fetchall(self) -> list[Dict[str, Any]]:
        rows = await self._cursor.fetchall()
        if not rows:
            return []
        columns = [description[0] for description in self._cursor.description]
        return [dict(zip(columns, row)) for row in rows]


class AsyncConnection:
    """Wrapper to make aiosqlite connection compatible with psycopg-style usage"""
    def __init__(self, connection: aiosqlite.Connection):
        self._connection = connection
    
    async def commit(self):
        await self._connection.commit()


@asynccontextmanager
async def get_connection() -> AsyncIterator[aiosqlite.Connection]:
    db_path = _get_database_path()
    async with aiosqlite.connect(db_path) as conn:
        # Enable foreign keys and row factory for dict-like access
        await conn.execute("PRAGMA foreign_keys = ON")
        conn.row_factory = aiosqlite.Row
        yield conn


@asynccontextmanager
async def get_cursor() -> AsyncIterator[AsyncCursor]:
    async with get_connection() as conn:
        async with conn.cursor() as cur:
            yield AsyncCursor(cur, conn)


async def ping() -> str:
    async with get_cursor() as cur:
        await cur.execute("select datetime('now') as now")
        row = await cur.fetchone()
        return str(row["now"]) if row else "unknown"


async def init_database():
    """Initialize database schema"""
    schema_sql = """
-- SQLite schema for TV+ Social Watch
-- Safe to run multiple times: uses IF NOT EXISTS

CREATE TABLE IF NOT EXISTS users (
  user_id TEXT PRIMARY KEY,
  name TEXT,
  avatar TEXT
);

CREATE TABLE IF NOT EXISTS rooms (
  room_id TEXT PRIMARY KEY,
  title TEXT,
  start_at DATETIME,
  host_id TEXT REFERENCES users(user_id)
);

CREATE TABLE IF NOT EXISTS catalog (
  content_id TEXT PRIMARY KEY,
  title TEXT,
  type TEXT,
  duration_min INTEGER,
  tags TEXT
);

CREATE TABLE IF NOT EXISTS expenses (
  expense_id TEXT PRIMARY KEY,
  room_id TEXT REFERENCES rooms(room_id),
  user_id TEXT REFERENCES users(user_id),
  amount REAL,
  note TEXT,
  weight REAL
);

CREATE TABLE IF NOT EXISTS emojis (
  room_id TEXT REFERENCES rooms(room_id),
  user_id TEXT REFERENCES users(user_id),
  emoji TEXT,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS chat (
  room_id TEXT REFERENCES rooms(room_id),
  user_id TEXT REFERENCES users(user_id),
  message TEXT,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS candidates (
  room_id TEXT REFERENCES rooms(room_id),
  content_id TEXT REFERENCES catalog(content_id)
);

CREATE TABLE IF NOT EXISTS votes (
  room_id TEXT REFERENCES rooms(room_id),
  content_id TEXT REFERENCES catalog(content_id),
  user_id TEXT REFERENCES users(user_id)
);

CREATE TABLE IF NOT EXISTS sync_events (
  room_id TEXT REFERENCES rooms(room_id),
  user_id TEXT REFERENCES users(user_id),
  action TEXT,
  ts DATETIME DEFAULT CURRENT_TIMESTAMP,
  position_sec INTEGER
);
"""
    
    async with get_connection() as conn:
        # Execute schema creation
        await conn.executescript(schema_sql)
        await conn.commit()


