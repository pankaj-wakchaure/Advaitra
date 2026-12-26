from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from chatkit.store import NotFoundError, Store
from chatkit.types import Attachment, Page, ThreadItem, ThreadMetadata
from pydantic import TypeAdapter as PydanticTypeAdapter

from app.config import settings


class ChatContext:
    def __init__(self, user_id: str, selected_symbol: str | None = None):
        self.user_id = user_id
        self.selected_symbol = selected_symbol


_thread_adapter = PydanticTypeAdapter(ThreadMetadata)
_item_adapter = PydanticTypeAdapter(ThreadItem)


class SQLiteChatKitStore(Store[ChatContext]):
    """Persistent ChatKit thread store with owner-scoped reads and writes."""

    def __init__(self, database_path: str | None = None):
        self.database_path = Path(database_path or settings.chatkit_db_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as connection:
            connection.executescript(
                """
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS chatkit_threads (
                    id TEXT PRIMARY KEY,
                    owner_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    data TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS ix_chatkit_threads_owner_created
                    ON chatkit_threads(owner_id, created_at);
                CREATE TABLE IF NOT EXISTS chatkit_items (
                    id TEXT PRIMARY KEY,
                    thread_id TEXT NOT NULL REFERENCES chatkit_threads(id) ON DELETE CASCADE,
                    owner_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    data TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS ix_chatkit_items_thread_created
                    ON chatkit_items(owner_id, thread_id, created_at);
                """
            )

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.database_path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    @staticmethod
    def _decode_thread(data: str) -> ThreadMetadata:
        return _thread_adapter.validate_json(data)

    @staticmethod
    def _decode_item(data: str) -> ThreadItem:
        return _item_adapter.validate_json(data)

    async def load_thread(self, thread_id: str, context: ChatContext) -> ThreadMetadata:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT data FROM chatkit_threads WHERE id=? AND owner_id=?",
                (thread_id, context.user_id),
            ).fetchone()
        if row is None:
            raise NotFoundError("Thread not found")
        return self._decode_thread(row["data"])

    async def save_thread(self, thread: ThreadMetadata, context: ChatContext) -> None:
        payload = thread.model_dump_json()
        created_at = thread.created_at.isoformat()
        with self._connection() as connection:
            existing = connection.execute(
                "SELECT owner_id FROM chatkit_threads WHERE id=?", (thread.id,)
            ).fetchone()
            if existing and existing["owner_id"] != context.user_id:
                raise NotFoundError("Thread not found")
            connection.execute(
                """INSERT INTO chatkit_threads(id, owner_id, created_at, data)
                   VALUES(?, ?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET created_at=excluded.created_at, data=excluded.data
                   WHERE chatkit_threads.owner_id=excluded.owner_id""",
                (thread.id, context.user_id, created_at, payload),
            )

    async def load_threads(
        self, limit: int, after: str | None, order: str, context: ChatContext
    ) -> Page[ThreadMetadata]:
        direction = "DESC" if order == "desc" else "ASC"
        with self._connection() as connection:
            rows = connection.execute(
                f"SELECT id, data FROM chatkit_threads WHERE owner_id=? ORDER BY created_at {direction}, id {direction}",
                (context.user_id,),
            ).fetchall()
        return self._page([self._decode_thread(row["data"]) for row in rows], after, limit)

    async def load_thread_items(
        self, thread_id: str, after: str | None, limit: int, order: str, context: ChatContext
    ) -> Page[ThreadItem]:
        direction = "DESC" if order == "desc" else "ASC"
        with self._connection() as connection:
            owner = connection.execute(
                "SELECT 1 FROM chatkit_threads WHERE id=? AND owner_id=?", (thread_id, context.user_id)
            ).fetchone()
            if owner is None:
                raise NotFoundError("Thread not found")
            rows = connection.execute(
                f"SELECT id, data FROM chatkit_items WHERE thread_id=? AND owner_id=? ORDER BY created_at {direction}, id {direction}",
                (thread_id, context.user_id),
            ).fetchall()
        return self._page([self._decode_item(row["data"]) for row in rows], after, limit)

    @staticmethod
    def _page(items: list, after: str | None, limit: int) -> Page:
        start = 0
        if after:
            for index, item in enumerate(items):
                if item.id == after:
                    start = index + 1
                    break
        data = items[start : start + limit]
        has_more = start + limit < len(items)
        cursor = data[-1].id if has_more and data else None
        return Page(data=data, has_more=has_more, after=cursor)

    async def add_thread_item(self, thread_id: str, item: ThreadItem, context: ChatContext) -> None:
        with self._connection() as connection:
            owner = connection.execute(
                "SELECT 1 FROM chatkit_threads WHERE id=? AND owner_id=?", (thread_id, context.user_id)
            ).fetchone()
            if owner is None:
                raise NotFoundError("Thread not found")
            connection.execute(
                "INSERT INTO chatkit_items(id, thread_id, owner_id, created_at, data) VALUES(?, ?, ?, ?, ?)",
                (item.id, thread_id, context.user_id, item.created_at.isoformat(), item.model_dump_json()),
            )

    async def save_item(self, thread_id: str, item: ThreadItem, context: ChatContext) -> None:
        with self._connection() as connection:
            owner = connection.execute(
                "SELECT 1 FROM chatkit_threads WHERE id=? AND owner_id=?", (thread_id, context.user_id)
            ).fetchone()
            if owner is None:
                raise NotFoundError("Thread not found")
            connection.execute(
                """INSERT INTO chatkit_items(id, thread_id, owner_id, created_at, data)
                   VALUES(?, ?, ?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET created_at=excluded.created_at, data=excluded.data
                   WHERE chatkit_items.thread_id=excluded.thread_id AND chatkit_items.owner_id=excluded.owner_id""",
                (item.id, thread_id, context.user_id, item.created_at.isoformat(), item.model_dump_json()),
            )

    async def load_item(self, thread_id: str, item_id: str, context: ChatContext) -> ThreadItem:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT data FROM chatkit_items WHERE id=? AND thread_id=? AND owner_id=?",
                (item_id, thread_id, context.user_id),
            ).fetchone()
        if row is None:
            raise NotFoundError("Thread item not found")
        return self._decode_item(row["data"])

    async def delete_thread(self, thread_id: str, context: ChatContext) -> None:
        with self._connection() as connection:
            connection.execute(
                "DELETE FROM chatkit_threads WHERE id=? AND owner_id=?", (thread_id, context.user_id)
            )

    async def delete_thread_item(self, thread_id: str, item_id: str, context: ChatContext) -> None:
        with self._connection() as connection:
            connection.execute(
                "DELETE FROM chatkit_items WHERE id=? AND thread_id=? AND owner_id=?",
                (item_id, thread_id, context.user_id),
            )

    async def save_attachment(self, attachment: Attachment, context: ChatContext) -> None:
        raise NotImplementedError("File attachments are not enabled for this deployment.")

    async def load_attachment(self, attachment_id: str, context: ChatContext) -> Attachment:
        raise NotFoundError("Attachment not found")

    async def delete_attachment(self, attachment_id: str, context: ChatContext) -> None:
        return None
