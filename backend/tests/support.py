"""Helpers shared by the tests.

The suite runs on SQLite by default. With SAMAJH_TEST_DATABASE_URL set to a postgres:// URL it runs
on that database instead, emptied before each test, so the Postgres path a serverless deployment
uses is exercised by the same tests:

    SAMAJH_TEST_DATABASE_URL=postgresql://postgres:pw@localhost:5432/samajh python -m pytest
"""
from __future__ import annotations

import asyncio
import os
from pathlib import Path

from app.storage import Store

DB_URL = os.environ.get("SAMAJH_TEST_DATABASE_URL", "").strip()
TABLES = ("lessons", "events", "reviews", "spend", "approvals")


def make_store(path: Path) -> Store:
    """A store on a fresh SQLite file at `path`, or on the shared test database when one is set."""
    return Store(DB_URL or path)


async def prepare(store: Store) -> Store:
    """Creates the schema; on the shared Postgres database also empties every table."""
    await store.init()
    if store.kind == "postgres":
        async with store._db() as db:  # noqa: SLF001 - test-only reset of a throwaway database
            for table in TABLES:
                await db.execute(f"DELETE FROM {table}")
            await db.commit()
    return store


def prepare_sync(store: Store) -> Store:
    return asyncio.run(prepare(store))
