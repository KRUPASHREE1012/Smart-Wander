from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class ReviewDatabase:
    def __init__(self, db_path: str = "pr_review_orchestrator/review.db") -> None:
        self.db_path = Path(db_path)
        if self.db_path.parent != Path("."):
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.db_path)
        try:
            yield connection
            connection.commit()
        finally:
            connection.close()

    def initialize(self) -> None:
        with self.connect() as connection:
            cursor = connection.cursor()
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS agent_outputs(
                    id INTEGER PRIMARY KEY,
                    pr_id TEXT,
                    agent_name TEXT,
                    output TEXT,
                    timestamp TEXT
                )
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS approvals(
                    id INTEGER PRIMARY KEY,
                    pr_id TEXT,
                    step INTEGER,
                    decision TEXT,
                    reviewer TEXT,
                    timestamp TEXT
                )
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS halted(
                    pr_id TEXT,
                    reason TEXT,
                    timestamp TEXT
                )
                """
            )

    def save_agent_output(self, pr_id: str, agent_name: str, output: Any) -> None:
        payload = output if isinstance(output, str) else json.dumps(output, ensure_ascii=True, indent=2)
        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO agent_outputs(pr_id, agent_name, output, timestamp)
                VALUES (?, ?, ?, ?)
                """,
                (pr_id, agent_name, payload, utc_now_iso()),
            )

    def save_approval(self, pr_id: str, step: int, decision: str, reviewer: str) -> None:
        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO approvals(pr_id, step, decision, reviewer, timestamp)
                VALUES (?, ?, ?, ?, ?)
                """,
                (pr_id, step, decision, reviewer, utc_now_iso()),
            )

    def save_halt(self, pr_id: str, reason: str) -> None:
        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO halted(pr_id, reason, timestamp)
                VALUES (?, ?, ?)
                """,
                (pr_id, reason, utc_now_iso()),
            )

    def load_agent_outputs(self, pr_id: str) -> dict[str, Any]:
        outputs: dict[str, Any] = {}
        with self.connect() as connection:
            rows = connection.execute(
                """
                SELECT agent_name, output
                FROM agent_outputs
                WHERE pr_id = ?
                ORDER BY id ASC
                """,
                (pr_id,),
            ).fetchall()
        for agent_name, raw_output in rows:
            try:
                outputs[agent_name] = json.loads(raw_output)
            except json.JSONDecodeError:
                outputs[agent_name] = raw_output
        return outputs
