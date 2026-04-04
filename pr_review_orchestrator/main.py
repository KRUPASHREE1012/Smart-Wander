from __future__ import annotations

import json
import os
import sys
import traceback

from agents.ask import run_ask_agent
from agents.coordinator import run_coordinator_agent
from agents.deep_policy import run_deep_policy_agent
from agents.early_policy import run_early_policy_agent
from agents.ingestion import run_ingestion_agent
from agents.reviewer import run_reviewer_agent
from agents.summarizer import run_summarizer_agent
from approval import ApprovalRejectedError, require_approval
from db import ReviewDatabase
from github_client import GitHubClient, load_github_context


def post_agent_output(
    github: GitHubClient,
    owner: str,
    repo: str,
    pr_number: int,
    agent_name: str,
    output: dict,
) -> None:
    rendered_output = json.dumps(output, ensure_ascii=True, indent=2)
    if len(rendered_output) > 5000:
        rendered_output = rendered_output[:5000] + "\n... truncated ..."
    github.post_issue_comment(
        owner,
        repo,
        pr_number,
        f"## {agent_name} Output\n```json\n{rendered_output}\n```",
    )


def halt_pipeline(
    db: ReviewDatabase,
    github: GitHubClient,
    pr_id: str,
    owner: str,
    repo: str,
    pr_number: int,
    reason: str,
) -> int:
    db.save_halt(pr_id=pr_id, reason=reason)
    github.post_issue_comment(
        owner,
        repo,
        pr_number,
        f"PR review pipeline halted.\n\nReason: {reason}",
    )
    print(f"[pipeline] Halted: {reason}")
    return 1


def main() -> int:
    github: GitHubClient | None = None
    db: ReviewDatabase | None = None
    owner = ""
    repo = ""
    pr_number = 0
    pr_id = ""

    try:
        token = os.getenv("GITHUB_TOKEN", "").strip()
        api_url = os.getenv("GITHUB_API_URL", "https://api.github.com").strip()
        db_path = os.getenv("REVIEW_DB_PATH", "pr_review_orchestrator/review.db").strip()

        github = GitHubClient(token=token, api_url=api_url)
        db = ReviewDatabase(db_path=db_path)
        owner, repo, pr_number = load_github_context()
        pr_id = str(pr_number)

        print(f"[pipeline] Starting review for {owner}/{repo} PR #{pr_number}")
        ingestion_output = run_ingestion_agent(github=github, db=db, owner=owner, repo=repo, pr_number=pr_number)
        post_agent_output(github, owner, repo, pr_number, "Ingestion Agent", ingestion_output)
        early_policy_output = run_early_policy_agent(db=db, pr_id=pr_id, ingestion_output=ingestion_output)
        post_agent_output(github, owner, repo, pr_number, "Early Policy Agent", early_policy_output)

        require_approval(
            github=github,
            db=db,
            pr_id=pr_id,
            owner=owner,
            repo=repo,
            pr_number=pr_number,
            step=3,
        )

        summarizer_output = run_summarizer_agent(db=db, pr_id=pr_id, ingestion_output=ingestion_output)
        post_agent_output(github, owner, repo, pr_number, "Summarizer Agent", summarizer_output)
        reviewer_output = run_reviewer_agent(db=db, pr_id=pr_id, ingestion_output=ingestion_output)
        post_agent_output(github, owner, repo, pr_number, "Reviewer Agent", reviewer_output)
        deep_policy_output = run_deep_policy_agent(db=db, pr_id=pr_id, ingestion_output=ingestion_output)
        post_agent_output(github, owner, repo, pr_number, "Deep Policy Agent", deep_policy_output)
        ask_output = run_ask_agent(
            db=db,
            pr_id=pr_id,
            ingestion_output=ingestion_output,
            reviewer_output=reviewer_output,
            deep_policy_output=deep_policy_output,
        )
        post_agent_output(github, owner, repo, pr_number, "Ask Agent", ask_output)

        require_approval(
            github=github,
            db=db,
            pr_id=pr_id,
            owner=owner,
            repo=repo,
            pr_number=pr_number,
            step=8,
        )

        run_coordinator_agent(
            github=github,
            db=db,
            pr_id=pr_id,
            owner=owner,
            repo=repo,
            pr_number=pr_number,
            summarizer_output=summarizer_output,
            reviewer_output=reviewer_output,
            early_policy_output=early_policy_output,
            deep_policy_output=deep_policy_output,
            ask_output=ask_output,
        )
        print("[pipeline] Completed successfully")
        return 0

    except ApprovalRejectedError as error:
        if github and db and pr_id:
            return halt_pipeline(db, github, pr_id, owner, repo, pr_number, str(error))
        print(str(error))
        return 1
    except TimeoutError as error:
        if github and db and pr_id:
            return halt_pipeline(db, github, pr_id, owner, repo, pr_number, str(error))
        print(str(error))
        return 1
    except Exception as error:
        traceback.print_exc()
        if github and db and pr_id:
            return halt_pipeline(db, github, pr_id, owner, repo, pr_number, f"Unhandled error: {error}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
