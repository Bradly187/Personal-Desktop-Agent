"""db — backward-compatible facade over the database layer.

The implementation lives in focused modules; this file only re-exports them so
the many existing ``from storage.db import AgentDB`` call sites keep working:

  storage/schema/agent.py      agent.db DDL, user_version, migrations
                               (schema source of truth — AGENTS.md Rule 1)
  storage/schema/analytics.py  analytics.duckdb DDL
  storage/agent_db.py          AgentDB — SQLite via aiosqlite; all operational
                               pipeline writes, delegating to storage/repositories/
  storage/analytics_db.py      AnalyticsDB — DuckDB; benchmark storage + analytical
                               queries (can ATTACH agent.db as TYPE SQLITE)

Do not add definitions here. New code may import from the modules above directly.

Tests: patch ``storage.agent_db`` (or ``storage.analytics_db``), not this module.
AgentDB reads its globals from its own module, so ``monkeypatch.setattr(storage.db,
...)`` only rebinds an alias here and silently has no effect.

Usage:
    # Startup (main.py):
    agent_db = AgentDB()
    await agent_db.open(Path("agent.db"))
    session_id = await agent_db.insert_session(mode="normal", git_hash="abc123")

    # Shutdown:
    await agent_db.close_session(session_id)
    await agent_db.close()

    # Benchmark (benchmark_models.py, synchronous):
    analytics = AnalyticsDB()
    analytics.open(Path("analytics.duckdb"))
    analytics.attach_agent_db(Path("agent.db"))
    run_id = analytics.insert_benchmark_run(ts=time.time(), git_hash="abc123")
    analytics.close()
"""

from __future__ import annotations

from storage.agent_db import _AIOSQLITE_AVAILABLE, AgentDB
from storage.analytics_db import _DUCKDB_AVAILABLE, AnalyticsDB
from storage.schema.agent import (
    _AGENT_DB_MIGRATIONS,
    _AGENT_DB_SCHEMA_VERSION,
    _DEFERRED_INDEXES,
    AGENT_DB_SCHEMA,
)
from storage.schema.analytics import _ANALYTICS_SCHEMA

__all__ = [
    "AgentDB",
    "AnalyticsDB",
    "AGENT_DB_SCHEMA",
    "_AGENT_DB_SCHEMA_VERSION",
    "_AGENT_DB_MIGRATIONS",
    "_DEFERRED_INDEXES",
    "_ANALYTICS_SCHEMA",
    "_AIOSQLITE_AVAILABLE",
    "_DUCKDB_AVAILABLE",
]
