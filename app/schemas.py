from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class FileChange(BaseModel):
    filename: str
    status: str = "modified"
    patch: str = ""
    additions: int = 0
    deletions: int = 0
    changes: int = 0


class PullRequestPayload(BaseModel):
    number: int = Field(..., alias="pr_number")
    repository: str
    title: str
    description: str = ""
    base_branch: str
    head_branch: str
    author: str
    files: list[FileChange]


class GitHubWebhookPayload(BaseModel):
    action: str
    repository: dict[str, Any]
    pull_request: dict[str, Any]


class CommentPayload(BaseModel):
    pr_number: int
    repository: str
    author: str
    body: str


class ApprovalDecisionPayload(BaseModel):
    step_number: int
    decision: Literal["approved", "rejected"]
    actor: str
    source: str = "dashboard"


class AgentOutputRecord(BaseModel):
    id: int
    pr_number: int
    repository: str
    agent_name: str
    step_number: int
    status: str
    output: dict[str, Any]
    created_at: str


class ApprovalRecord(BaseModel):
    id: int
    pr_number: int
    repository: str
    step_number: int
    decision: str
    actor: str
    source: str
    created_at: str


class HaltRecord(BaseModel):
    id: int
    pr_number: int
    repository: str
    step_number: int
    reason: str
    created_at: str


class PipelineState(BaseModel):
    pr_number: int
    repository: str
    status: str
    title: str
    current_step: int
    final_decision: str | None
    summary: str | None
    awaiting_step: int | None = None
    outputs: list[AgentOutputRecord]
    approvals: list[ApprovalRecord]
    halted: list[HaltRecord]
