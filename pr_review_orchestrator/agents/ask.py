from __future__ import annotations

from db import ReviewDatabase


def run_ask_agent(
    db: ReviewDatabase,
    pr_id: str,
    ingestion_output: dict,
    reviewer_output: dict,
    deep_policy_output: dict,
) -> dict:
    questions: list[str] = []

    if reviewer_output.get("issue_count", 0) > 0:
        questions.append("Can you confirm how the flagged code paths are covered by tests or manual validation?")

    if any("no test files were changed" in violation.lower() for violation in deep_policy_output.get("violations", [])):
        questions.append("What is the rollback or verification plan if this change regresses production behavior?")

    questions.append(
        f"Are there any edge cases on the `{ingestion_output.get('base_branch', 'base')}` to "
        f"`{ingestion_output.get('head_branch', 'head')}` merge path that reviewers should validate manually?"
    )

    output = {
        "questions": questions[:3],
    }
    db.save_agent_output(pr_id=pr_id, agent_name="ask", output=output)
    print(f"[ask] Generated {len(output['questions'])} review questions")
    return output
