from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.llm import LLMClient
from app.models import AgentResult, PullRequestContext


@dataclass(slots=True)
class BaseAgent:
    name: str
    step_number: int

    def run(self, pr: PullRequestContext, history: dict[str, Any], llm: LLMClient) -> AgentResult:
        raise NotImplementedError


class IngestionAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(name="ingestion_agent", step_number=1)

    def run(self, pr: PullRequestContext, history: dict[str, Any], llm: LLMClient) -> AgentResult:
        return AgentResult(
            self.name,
            self.step_number,
            "completed",
            {
                "title": pr.title,
                "base_branch": pr.base_branch,
                "files": pr.file_names,
                "diff_size": pr.diff_size,
            },
        )


class EarlyPolicyAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(name="early_policy_agent", step_number=2)

    def run(self, pr: PullRequestContext, history: dict[str, Any], llm: LLMClient) -> AgentResult:
        violations: list[str] = []
        severity = "low"
        if not pr.description.strip():
            violations.append("PR description is missing.")
            severity = "high"
        if len(pr.title) < 8 or not pr.title[0].isupper():
            violations.append("PR title should be descriptive and use sentence case.")
            severity = "medium" if severity == "low" else severity
        if pr.diff_size > 500:
            violations.append("PR exceeds the recommended size threshold of 500 changed lines.")
            severity = "high"
        return AgentResult(
            self.name,
            self.step_number,
            "completed" if not violations else "attention_needed",
            {"violations": violations, "severity": severity},
        )


class SummarizerAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(name="summarizer_agent", step_number=4)

    def run(self, pr: PullRequestContext, history: dict[str, Any], llm: LLMClient) -> AgentResult:
        changed_files = [file["filename"] for file in pr.files]
        tests = [name for name in changed_files if "test" in name.lower()]
        return AgentResult(
            self.name,
            self.step_number,
            "completed",
            {
                "summary": llm.summarize_changes(pr),
                "features_added": changed_files[:5],
                "changes_made": len(changed_files),
                "tests_added": tests,
            },
        )


class ReviewerAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(name="reviewer_agent", step_number=5)

    def run(self, pr: PullRequestContext, history: dict[str, Any], llm: LLMClient) -> AgentResult:
        issues: list[dict[str, str]] = []
        for file in pr.files:
            filename = file["filename"]
            patch = file.get("patch", "")
            if "TODO" in patch:
                issues.append(
                    {
                        "file": filename,
                        "issue": "Diff still contains TODO markers that may indicate unfinished behavior.",
                        "severity": "medium",
                        "suggestion": "Resolve TODOs or convert them into tracked follow-up tasks before merge.",
                    }
                )
            if "cache" in filename.lower() and "ttl" in patch.lower():
                issues.append(
                    {
                        "file": filename,
                        "issue": "Caching logic appears to use TTL-related behavior; verify configurability and invalidation paths.",
                        "severity": "medium",
                        "suggestion": "Expose TTL via config and add tests covering stale reads and refresh behavior.",
                    }
                )
            if "except Exception" in patch or "catch (error)" in patch:
                issues.append(
                    {
                        "file": filename,
                        "issue": "Broad exception handling can hide real failures.",
                        "severity": "high",
                        "suggestion": "Catch narrower exception types and log structured failure details.",
                    }
                )
        if not issues:
            issues.append(
                {
                    "file": "general",
                    "issue": "No obvious static issues detected from heuristics; deeper runtime validation still recommended.",
                    "severity": "low",
                    "suggestion": "Run targeted tests and inspect critical control flow before approval.",
                }
            )
        return AgentResult(self.name, self.step_number, "completed", {"issues": issues})


class DeepPolicyAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(name="deep_policy_agent", step_number=6)

    def run(self, pr: PullRequestContext, history: dict[str, Any], llm: LLMClient) -> AgentResult:
        violations: list[dict[str, str]] = []
        has_test = any("test" in file["filename"].lower() for file in pr.files)
        touches_auth = any(
            token in file["filename"].lower()
            for file in pr.files
            for token in ("auth", "permission", "security", "token")
        )
        if not has_test and pr.diff_size > 40:
            violations.append(
                {
                    "policy_violation": "Meaningful code changes are missing automated tests.",
                    "expected": "Add unit or integration coverage for the changed behavior.",
                }
            )
        if touches_auth:
            violations.append(
                {
                    "policy_violation": "Security-sensitive files were changed.",
                    "expected": "Confirm authz/authn scenarios, secrets handling, and negative-path testing.",
                }
            )
        if not violations:
            violations.append(
                {
                    "policy_violation": "No blocking policy violations detected.",
                    "expected": "Maintain standard regression and observability checks.",
                }
            )
        return AgentResult(self.name, self.step_number, "completed", {"violations": violations})


class AskAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(name="ask_agent", step_number=7)

    def run(self, pr: PullRequestContext, history: dict[str, Any], llm: LLMClient) -> AgentResult:
        return AgentResult(self.name, self.step_number, "completed", {"questions": llm.generate_questions(pr)})


class CoordinatorAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(name="coordinator_agent", step_number=9)

    def run(self, pr: PullRequestContext, history: dict[str, Any], llm: LLMClient) -> AgentResult:
        summary = history["summarizer_agent"]["summary"]
        reviewer_issues = history["reviewer_agent"]["issues"]
        policies = history["deep_policy_agent"]["violations"]
        questions = history["ask_agent"]["questions"]
        blocking = [issue for issue in reviewer_issues if issue["severity"] == "high"]
        final_decision = "changes_requested" if blocking else "approved_with_notes"
        review_comment = (
            f"{summary}\n\n"
            f"Issues:\n{llm.bullet_list(issue['issue'] for issue in reviewer_issues)}\n\n"
            f"Questions:\n{llm.bullet_list(questions)}\n\n"
            f"Final decision: {final_decision}"
        )
        return AgentResult(
            self.name,
            self.step_number,
            "completed",
            {
                "summary": summary,
                "issues": reviewer_issues,
                "policy_notes": policies,
                "questions": questions,
                "final_decision": final_decision,
                "review_comment": review_comment,
            },
        )


def build_agents() -> list[BaseAgent]:
    return [
        IngestionAgent(),
        EarlyPolicyAgent(),
        SummarizerAgent(),
        ReviewerAgent(),
        DeepPolicyAgent(),
        AskAgent(),
        CoordinatorAgent(),
    ]
