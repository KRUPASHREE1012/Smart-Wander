from __future__ import annotations

from db import ReviewDatabase
from github_client import GitHubClient


def run_ingestion_agent(
    github: GitHubClient,
    db: ReviewDatabase,
    owner: str,
    repo: str,
    pr_number: int,
) -> dict:
    pr_data = github.read_pr_bundle(owner, repo, pr_number)
    output = {
        "title": pr_data["title"],
        "description": pr_data["description"],
        "author": pr_data["author"],
        "base_branch": pr_data["base_branch"],
        "head_branch": pr_data["head_branch"],
        "changed_files": pr_data["changed_files"],
        "additions": pr_data["additions"],
        "deletions": pr_data["deletions"],
        "files": [
            {
                "filename": item.get("filename"),
                "status": item.get("status"),
                "changes": item.get("changes"),
                "additions": item.get("additions"),
                "deletions": item.get("deletions"),
                "patch": item.get("patch", ""),
            }
            for item in pr_data["files"]
        ],
        "diff": pr_data["diff"],
    }
    db.save_agent_output(pr_id=str(pr_number), agent_name="ingestion", output=output)
    print(f"[ingestion] Stored PR metadata for #{pr_number}")
    return output
