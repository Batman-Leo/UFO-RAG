"""Chainlit thread persistence (SQLite) + local login for sidebar history."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

import chainlit as cl
from chainlit.data.sql_alchemy import SQLAlchemyDataLayer
from chainlit.user import User
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

ROOT = Path(__file__).resolve().parent.parent

SQLITE_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    "id" TEXT PRIMARY KEY,
    "identifier" TEXT NOT NULL UNIQUE,
    "metadata" TEXT NOT NULL DEFAULT '{}',
    "createdAt" TEXT
);

CREATE TABLE IF NOT EXISTS threads (
    "id" TEXT PRIMARY KEY,
    "createdAt" TEXT,
    "name" TEXT,
    "userId" TEXT,
    "userIdentifier" TEXT,
    "tags" TEXT,
    "metadata" TEXT,
    FOREIGN KEY ("userId") REFERENCES users("id") ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS steps (
    "id" TEXT PRIMARY KEY,
    "name" TEXT NOT NULL,
    "type" TEXT NOT NULL,
    "threadId" TEXT NOT NULL,
    "parentId" TEXT,
    "streaming" BOOLEAN NOT NULL,
    "waitForAnswer" BOOLEAN,
    "isError" BOOLEAN,
    "metadata" TEXT,
    "tags" TEXT,
    "input" TEXT,
    "output" TEXT,
    "createdAt" TEXT,
    "command" TEXT,
    "start" TEXT,
    "end" TEXT,
    "generation" TEXT,
    "showInput" TEXT,
    "language" TEXT,
    "indent" INTEGER,
    "defaultOpen" BOOLEAN,
    "modes" TEXT,
    FOREIGN KEY ("threadId") REFERENCES threads("id") ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS elements (
    "id" TEXT PRIMARY KEY,
    "threadId" TEXT,
    "type" TEXT,
    "url" TEXT,
    "chainlitKey" TEXT,
    "name" TEXT NOT NULL,
    "display" TEXT,
    "objectKey" TEXT,
    "size" TEXT,
    "page" INTEGER,
    "language" TEXT,
    "forId" TEXT,
    "mime" TEXT,
    "props" TEXT,
    FOREIGN KEY ("threadId") REFERENCES threads("id") ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS feedbacks (
    "id" TEXT PRIMARY KEY,
    "forId" TEXT NOT NULL,
    "threadId" TEXT NOT NULL,
    "value" INTEGER NOT NULL,
    "comment" TEXT,
    FOREIGN KEY ("threadId") REFERENCES threads("id") ON DELETE CASCADE
);
"""


def _db_path() -> Path:
    custom = os.getenv("CHAINLIT_SQLITE_PATH")
    if custom:
        return Path(custom).expanduser().resolve()
    return ROOT / ".chainlit" / "chat_history.db"


def conninfo() -> str:
    path = _db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite+aiosqlite:///{path}"


async def ensure_sqlite_schema(db_conninfo: str) -> None:
    engine = create_async_engine(db_conninfo)
    async with engine.begin() as conn:
        for statement in SQLITE_SCHEMA.strip().split(";"):
            stmt = statement.strip()
            if stmt:
                await conn.execute(text(stmt))
    await engine.dispose()


def _ensure_auth_secret() -> None:
    os.environ.setdefault(
        "CHAINLIT_AUTH_SECRET",
        "ufo-rag-local-dev-secret-change-in-production",
    )


def _repair_orphan_assistant_parents() -> None:
    """Fix legacy rows whose parentId pointed at ephemeral on_message run steps."""
    path = _db_path()
    if not path.is_file():
        return
    import sqlite3

    conn = sqlite3.connect(path)
    conn.execute(
        """
        UPDATE steps
        SET parentId = NULL
        WHERE type = 'assistant_message'
          AND parentId IS NOT NULL
          AND parentId NOT IN (SELECT id FROM steps)
        """
    )
    conn.commit()
    conn.close()


@cl.on_app_startup
async def init_chainlit_persistence() -> None:
    _ensure_auth_secret()
    await ensure_sqlite_schema(conninfo())
    _repair_orphan_assistant_parents()


@cl.data_layer
def get_chainlit_data_layer() -> SQLAlchemyDataLayer:
    return SQLAlchemyDataLayer(conninfo=conninfo(), show_logger=False)


@cl.password_auth_callback
async def local_password_auth(username: str, password: str) -> Optional[User]:
    """Local dev login — required for sidebar thread history."""
    expected_user = os.getenv("CHAINLIT_AUTH_USER", "local")
    expected_pass = os.getenv("CHAINLIT_AUTH_PASSWORD", "local")
    if username == expected_user and password == expected_pass:
        return User(identifier=username, metadata={"role": "user"})
    return None
