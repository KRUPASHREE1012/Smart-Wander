from __future__ import annotations

import shutil
import unittest
from pathlib import Path

from app.db import Database
from app.models import PullRequestContext
from app.orchestrator import ReviewOrchestrator


class ReviewOrchestratorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = Path("test_artifacts") / self._testMethodName
        if self.temp_dir.exists():
            shutil.rmtree(self.temp_dir)
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        self.db = Database(path=str(self.temp_dir / "test.db"))
        self.db.init()
        self.orchestrator = ReviewOrchestrator(self.db)

    def tearDown(self) -> None:
        if self.temp_dir.exists():
            shutil.rmtree(self.temp_dir)

    def make_pr(self) -> PullRequestContext:
        return PullRequestContext(
            pr_number=1,
            repository="acme/api",
            title="Add cache layer",
            description="Adds caching around the read path.",
            base_branch="main",
            head_branch="feature/cache-layer",
            author="alice",
            files=[
                {
                    "filename": "app/cache.py",
                    "status": "modified",
                    "patch": "CACHE_TTL = 60\n# TODO configurable ttl\n",
                    "additions": 10,
                    "deletions": 1,
                    "changes": 11,
                }
            ],
        )

    def test_pipeline_waits_for_first_human_gate(self) -> None:
        state = self.orchestrator.start(self.make_pr())
        self.assertEqual(state["status"], "awaiting_human")
        self.assertEqual(state["awaiting_step"], 3)
        self.assertEqual(len(state["outputs"]), 2)

    def test_pipeline_completes_after_two_approvals(self) -> None:
        self.orchestrator.start(self.make_pr())
        self.orchestrator.record_approval(
            pr_number=1,
            repository="acme/api",
            step_number=3,
            decision="approved",
            actor="reviewer",
            source="test",
        )
        state = self.orchestrator.record_approval(
            pr_number=1,
            repository="acme/api",
            step_number=8,
            decision="approved",
            actor="reviewer",
            source="test",
        )
        self.assertEqual(state["status"], "completed")
        self.assertEqual(state["final_decision"], "approved_with_notes")
        self.assertEqual(state["outputs"][-1]["agent_name"], "coordinator_agent")

    def test_rejection_halts_pipeline(self) -> None:
        self.orchestrator.start(self.make_pr())
        state = self.orchestrator.record_approval(
            pr_number=1,
            repository="acme/api",
            step_number=3,
            decision="rejected",
            actor="reviewer",
            source="test",
        )
        self.assertEqual(state["status"], "halted")
        self.assertEqual(state["final_decision"], "rejected")
        self.assertEqual(state["halted"][0]["step_number"], 3)


if __name__ == "__main__":
    unittest.main()
