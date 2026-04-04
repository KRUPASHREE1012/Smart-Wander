from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(slots=True)
class PullRequestContext:
    pr_number: int
    repository: str
    title: str
    description: str
    base_branch: str
    head_branch: str
    author: str
    files: list[dict[str, Any]]
    comments: list[dict[str, Any]] = field(default_factory=list)

    @property
    def diff_size(self) -> int:
        return sum(abs(file.get("changes", 0)) for file in self.files)

    @property
    def file_names(self) -> list[str]:
        return [file["filename"] for file in self.files]


@dataclass(slots=True)
class AgentResult:
    agent_name: str
    step_number: int
    status: str
    output: dict[str, Any]
    created_at: str = field(default_factory=utc_now)
