from __future__ import annotations

from dataclasses import asdict
from typing import Any

from app.agents import build_agents
from app.db import Database
from app.llm import LLMClient
from app.models import PullRequestContext, utc_now


class ReviewOrchestrator:
    def __init__(self, db: Database, llm: LLMClient | None = None) -> None:
        self.db = db
        self.llm = llm or LLMClient()
        self.agents = build_agents()

    def start(self, pr: PullRequestContext) -> dict[str, Any]:
        self.db.upsert_pull_request(
            pr_number=pr.pr_number,
            repository=pr.repository,
            title=pr.title,
            status="running",
            current_step=0,
            final_decision=None,
            summary=None,
            payload=asdict(pr),
            updated_at=utc_now(),
        )
        return self._run_until_pause(pr)

    def resume(self, pr_number: int, repository: str) -> dict[str, Any]:
        stored = self.db.get_pull_request(pr_number, repository)
        if not stored:
            raise ValueError("Pull request not found.")
        return self._run_until_pause(PullRequestContext(**stored["payload"]))

    def record_approval(
        self,
        *,
        pr_number: int,
        repository: str,
        step_number: int,
        decision: str,
        actor: str,
        source: str,
    ) -> dict[str, Any]:
        self.db.insert_approval(
            pr_number=pr_number,
            repository=repository,
            step_number=step_number,
            decision=decision,
            actor=actor,
            source=source,
            created_at=utc_now(),
        )
        stored = self.db.get_pull_request(pr_number, repository)
        if not stored:
            raise ValueError("Pull request not found.")

        if decision == "rejected":
            self.db.insert_halt(
                pr_number=pr_number,
                repository=repository,
                step_number=step_number,
                reason=f"Human rejected pipeline at step {step_number}.",
                created_at=utc_now(),
            )
            self.db.upsert_pull_request(
                pr_number=pr_number,
                repository=repository,
                title=stored["title"],
                status="halted",
                current_step=step_number,
                final_decision="rejected",
                summary=stored["summary"],
                payload=stored["payload"],
                updated_at=utc_now(),
            )
            return self.get_state(pr_number, repository)

        return self.resume(pr_number, repository)

    def apply_comment(self, pr_number: int, repository: str, actor: str, body: str) -> dict[str, Any]:
        normalized = body.strip().lower()
        command_map = {
            "/approve-step 3": (3, "approved"),
            "/reject-step 3": (3, "rejected"),
            "/approve-step 8": (8, "approved"),
            "/reject-step 8": (8, "rejected"),
        }
        if normalized not in command_map:
            return self.get_state(pr_number, repository)
        step_number, decision = command_map[normalized]
        return self.record_approval(
            pr_number=pr_number,
            repository=repository,
            step_number=step_number,
            decision=decision,
            actor=actor,
            source="comment",
        )

    def get_state(self, pr_number: int, repository: str) -> dict[str, Any]:
        stored = self.db.get_pull_request(pr_number, repository)
        if not stored:
            raise ValueError("Pull request not found.")
        return {
            "pr_number": pr_number,
            "repository": repository,
            "status": stored["status"],
            "title": stored["title"],
            "current_step": stored["current_step"],
            "final_decision": stored["final_decision"],
            "summary": stored["summary"],
            "awaiting_step": stored["current_step"] if stored["status"] == "awaiting_human" else None,
            "outputs": self.db.list_agent_outputs(pr_number, repository),
            "approvals": self.db.list_approvals(pr_number, repository),
            "halted": self.db.list_halts(pr_number, repository),
        }

    def list_states(self) -> list[dict[str, Any]]:
        return [
            self.get_state(stored["pr_number"], stored["repository"])
            for stored in self.db.list_pull_requests()
        ]

    def _run_until_pause(self, pr: PullRequestContext) -> dict[str, Any]:
        completed_steps = {row["step_number"] for row in self.db.list_agent_outputs(pr.pr_number, pr.repository)}
        history = {
            row["agent_name"]: row["output"]
            for row in self.db.list_agent_outputs(pr.pr_number, pr.repository)
        }
        approvals = {
            row["step_number"]: row["decision"]
            for row in self.db.list_approvals(pr.pr_number, pr.repository)
        }

        for agent in self.agents:
            if agent.step_number in completed_steps:
                continue
            if agent.step_number == 4 and approvals.get(3) != "approved":
                return self._pause(pr, 3)
            if agent.step_number == 9 and approvals.get(8) != "approved":
                return self._pause(pr, 8)

            result = agent.run(pr, history, self.llm)
            self.db.insert_agent_output(
                pr_number=pr.pr_number,
                repository=pr.repository,
                agent_name=result.agent_name,
                step_number=result.step_number,
                status=result.status,
                output=result.output,
                created_at=result.created_at,
            )
            history[result.agent_name] = result.output
            self.db.upsert_pull_request(
                pr_number=pr.pr_number,
                repository=pr.repository,
                title=pr.title,
                status="completed" if result.step_number == 9 else "running",
                current_step=result.step_number,
                final_decision=history.get("coordinator_agent", {}).get("final_decision"),
                summary=history.get("summarizer_agent", {}).get("summary"),
                payload=asdict(pr),
                updated_at=utc_now(),
            )

        return self.get_state(pr.pr_number, pr.repository)

    def _pause(self, pr: PullRequestContext, step_number: int) -> dict[str, Any]:
        stored = self.db.get_pull_request(pr.pr_number, pr.repository)
        self.db.upsert_pull_request(
            pr_number=pr.pr_number,
            repository=pr.repository,
            title=stored["title"] if stored else pr.title,
            status="awaiting_human",
            current_step=step_number,
            final_decision=stored["final_decision"] if stored else None,
            summary=stored["summary"] if stored else None,
            payload=asdict(pr),
            updated_at=utc_now(),
        )
        return self.get_state(pr.pr_number, pr.repository)
