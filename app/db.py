from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from app.config import settings


class Database:
    def __init__(self, path: str | None = None) -> None:
        self.path = path or settings.database_path
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def init(self) -> None:
        with self.connection() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS pull_requests (
                    pr_number INTEGER NOT NULL,
                    repository TEXT NOT NULL,
                    title TEXT NOT NULL,
                    status TEXT NOT NULL,
                    current_step INTEGER NOT NULL DEFAULT 0,
                    final_decision TEXT,
                    summary TEXT,
                    payload_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (pr_number, repository)
                );

                CREATE TABLE IF NOT EXISTS agents_outputs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    pr_number INTEGER NOT NULL,
                    repository TEXT NOT NULL,
                    agent_name TEXT NOT NULL,
                    step_number INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    output_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS approvals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    pr_number INTEGER NOT NULL,
                    repository TEXT NOT NULL,
                    step_number INTEGER NOT NULL,
                    decision TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    source TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS halted (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    pr_number INTEGER NOT NULL,
                    repository TEXT NOT NULL,
                    step_number INTEGER NOT NULL,
                    reason TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )

    def upsert_pull_request(
        self,
        *,
        pr_number: int,
        repository: str,
        title: str,
        status: str,
        current_step: int,
        payload: dict[str, Any],
        updated_at: str,
        final_decision: str | None = None,
        summary: str | None = None,
    ) -> None:
        with self.connection() as conn:
            conn.execute(
                """
                INSERT INTO pull_requests (
                    pr_number, repository, title, status, current_step,
                    final_decision, summary, payload_json, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(pr_number, repository) DO UPDATE SET
                    title = excluded.title,
                    status = excluded.status,
                    current_step = excluded.current_step,
                    final_decision = excluded.final_decision,
                    summary = excluded.summary,
                    payload_json = excluded.payload_json,
                    updated_at = excluded.updated_at
                """,
                (
                    pr_number,
                    repository,
                    title,
                    status,
                    current_step,
                    final_decision,
                    summary,
                    json.dumps(payload),
                    updated_at,
                ),
            )

    def insert_agent_output(
        self,
        *,
        pr_number: int,
        repository: str,
        agent_name: str,
        step_number: int,
        status: str,
        output: dict[str, Any],
        created_at: str,
    ) -> None:
        with self.connection() as conn:
            conn.execute(
                """
                INSERT INTO agents_outputs (
                    pr_number, repository, agent_name, step_number, status,
                    output_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    pr_number,
                    repository,
                    agent_name,
                    step_number,
                    status,
                    json.dumps(output),
                    created_at,
                ),
            )

    def insert_approval(
        self,
        *,
        pr_number: int,
        repository: str,
        step_number: int,
        decision: str,
        actor: str,
        source: str,
        created_at: str,
    ) -> None:
        with self.connection() as conn:
            conn.execute(
                """
                INSERT INTO approvals (
                    pr_number, repository, step_number, decision, actor, source, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (pr_number, repository, step_number, decision, actor, source, created_at),
            )

    def insert_halt(
        self,
        *,
        pr_number: int,
        repository: str,
        step_number: int,
        reason: str,
        created_at: str,
    ) -> None:
        with self.connection() as conn:
            conn.execute(
                """
                INSERT INTO halted (pr_number, repository, step_number, reason, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (pr_number, repository, step_number, reason, created_at),
            )

    def get_pull_request(self, pr_number: int, repository: str) -> dict[str, Any] | None:
        with self.connection() as conn:
            row = conn.execute(
                """
                SELECT pr_number, repository, title, status, current_step, final_decision,
                       summary, payload_json, updated_at
                FROM pull_requests
                WHERE pr_number = ? AND repository = ?
                """,
                (pr_number, repository),
            ).fetchone()
        if not row:
            return None
        return {
            "pr_number": row["pr_number"],
            "repository": row["repository"],
            "title": row["title"],
            "status": row["status"],
            "current_step": row["current_step"],
            "final_decision": row["final_decision"],
            "summary": row["summary"],
            "payload": json.loads(row["payload_json"]),
            "updated_at": row["updated_at"],
        }

    def list_pull_requests(self) -> list[dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute(
                """
                SELECT pr_number, repository, title, status, current_step, final_decision,
                       summary, payload_json, updated_at
                FROM pull_requests
                ORDER BY updated_at DESC
                """
            ).fetchall()
        return [
            {
                "pr_number": row["pr_number"],
                "repository": row["repository"],
                "title": row["title"],
                "status": row["status"],
                "current_step": row["current_step"],
                "final_decision": row["final_decision"],
                "summary": row["summary"],
                "payload": json.loads(row["payload_json"]),
                "updated_at": row["updated_at"],
            }
            for row in rows
        ]

    def list_agent_outputs(self, pr_number: int, repository: str) -> list[dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute(
                """
                SELECT id, pr_number, repository, agent_name, step_number, status,
                       output_json, created_at
                FROM agents_outputs
                WHERE pr_number = ? AND repository = ?
                ORDER BY id ASC
                """,
                (pr_number, repository),
            ).fetchall()
        return [
            {
                "id": row["id"],
                "pr_number": row["pr_number"],
                "repository": row["repository"],
                "agent_name": row["agent_name"],
                "step_number": row["step_number"],
                "status": row["status"],
                "output": json.loads(row["output_json"]),
                "created_at": row["created_at"],
            }
            for row in rows
        ]

    def list_approvals(self, pr_number: int, repository: str) -> list[dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute(
                """
                SELECT id, pr_number, repository, step_number, decision, actor, source, created_at
                FROM approvals
                WHERE pr_number = ? AND repository = ?
                ORDER BY id ASC
                """,
                (pr_number, repository),
            ).fetchall()
        return [dict(row) for row in rows]

    def list_halts(self, pr_number: int, repository: str) -> list[dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute(
                """
                SELECT id, pr_number, repository, step_number, reason, created_at
                FROM halted
                WHERE pr_number = ? AND repository = ?
                ORDER BY id ASC
                """,
                (pr_number, repository),
            ).fetchall()
        return [dict(row) for row in rows]
