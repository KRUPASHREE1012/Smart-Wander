from __future__ import annotations

from typing import Iterable

from app.models import PullRequestContext


class LLMClient:
    """Deterministic fallback behavior that can later be swapped for real LLM calls."""

    def summarize_changes(self, pr: PullRequestContext) -> str:
        features = []
        tests = []
        for file in pr.files:
            filename = file["filename"]
            if "test" in filename.lower():
                tests.append(filename)
            if filename.endswith((".py", ".ts", ".tsx", ".js")):
                features.append(f"{filename} ({file.get('changes', 0)} lines touched)")
        feature_text = ", ".join(features[:4]) if features else "no implementation files detected"
        test_text = ", ".join(tests[:4]) if tests else "no explicit test files detected"
        return (
            f"PR '{pr.title}' targets {pr.base_branch} from {pr.head_branch}. "
            f"Key touched files: {feature_text}. Test impact: {test_text}."
        )

    def generate_questions(self, pr: PullRequestContext) -> list[str]:
        questions = []
        file_names = " ".join(pr.file_names).lower()
        if "config" in file_names:
            questions.append("Can configuration values be overridden per environment?")
        if pr.diff_size > 250:
            questions.append("What is the rollback plan if this larger-than-average change regresses in production?")
        questions.append("Which edge cases were considered for failure and retry scenarios?")
        return questions[:3]

    def bullet_list(self, items: Iterable[str]) -> str:
        return "\n".join(f"- {item}" for item in items)
