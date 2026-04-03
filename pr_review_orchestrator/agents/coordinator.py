from __future__ import annotations

from db import ReviewDatabase
from github_client import GitHubClient


def _risk_level(issues: int, violations: int) -> str:
    total = issues + violations
    if total >= 5:
        return "HIGH"
    if total >= 2:
        return "MEDIUM"
    return "LOW"


def _recommendation(issues: int, violations: int) -> str:
    return "CHANGES REQUIRED" if issues or violations else "APPROVE"


def run_coordinator_agent(
    github: GitHubClient,
    db: ReviewDatabase,
    pr_id: str,
    owner: str,
    repo: str,
    pr_number: int,
    summarizer_output: dict,
    reviewer_output: dict,
    early_policy_output: dict,
    deep_policy_output: dict,
    ask_output: dict,
) -> dict:
    code_issues = reviewer_output.get("issues", [])
    policy_violations = early_policy_output.get("violations", []) + deep_policy_output.get("violations", [])
    questions = ask_output.get("questions", [])
    risk = _risk_level(len(code_issues), len(policy_violations))
    recommendation = _recommendation(len(code_issues), len(policy_violations))

    code_issue_lines = (
        "\n".join(f"- {item['file']}: {item['issue']}" for item in code_issues)
        if code_issues
        else "- No code issues detected."
    )
    policy_lines = (
        "\n".join(f"- {item}" for item in policy_violations)
        if policy_violations
        else "- No policy violations detected."
    )
    question_lines = "\n".join(f"- {item}" for item in questions) if questions else "- No open questions."

    final_comment = (
        "## PR Review Summary\n"
        "### Overview\n"
        f"{summarizer_output.get('overview', 'No overview available.')}\n"
        "### Code Issues\n"
        f"{code_issue_lines}\n"
        "### Policy Violations\n"
        f"{policy_lines}\n"
        "### Questions\n"
        f"{question_lines}\n"
        "### Risk Level\n"
        f"{risk}\n"
        "### Final Recommendation\n"
        f"{recommendation}"
    )

    github.post_issue_comment(owner, repo, pr_number, final_comment)

    output = {
        "risk_level": risk,
        "final_recommendation": recommendation,
        "comment": final_comment,
    }
    db.save_agent_output(pr_id=pr_id, agent_name="coordinator", output=output)
    print("[coordinator] Posted final PR summary")
    return output
