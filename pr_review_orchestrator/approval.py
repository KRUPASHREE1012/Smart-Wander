from __future__ import annotations

import os
import re
import time
from dataclasses import dataclass

from db import ReviewDatabase
from github_client import GitHubClient


APPROVE_TEMPLATE = re.compile(r"^/approve-step\s+(\d+)\s*$", re.IGNORECASE)
REJECT_TEMPLATE = re.compile(r"^/reject-step\s+(\d+)\s*$", re.IGNORECASE)


class ApprovalRejectedError(RuntimeError):
    pass


@dataclass
class ApprovalDecision:
    step: int
    decision: str
    reviewer: str
    comment_id: int


def _parse_decision(body: str, expected_step: int) -> str | None:
    stripped = body.strip()
    approve_match = APPROVE_TEMPLATE.match(stripped)
    if approve_match and int(approve_match.group(1)) == expected_step:
        return "approved"
    reject_match = REJECT_TEMPLATE.match(stripped)
    if reject_match and int(reject_match.group(1)) == expected_step:
        return "rejected"
    return None


def wait_for_approval(
    github: GitHubClient,
    db: ReviewDatabase,
    pr_id: str,
    owner: str,
    repo: str,
    pr_number: int,
    step: int,
) -> ApprovalDecision:
    timeout_seconds = int(os.getenv("APPROVAL_TIMEOUT_SECONDS", "600"))
    poll_interval = int(os.getenv("APPROVAL_POLL_INTERVAL", "3"))
    start_time = time.time()
    seen_comment_ids: set[int] = set()

    instruction = (
        f"Approval gate reached for step {step}.\n\n"
        f"Comment `/approve-step {step}` to continue or `/reject-step {step}` to stop this run.\n\n"
        f"Polling every {poll_interval} seconds for up to {timeout_seconds} seconds."
    )
    instruction_comment = github.post_issue_comment(owner, repo, pr_number, instruction)
    instruction_comment_id = int(instruction_comment.get("id", 0))
    print(f"[approval] Waiting for step {step} decision on PR #{pr_number}")

    while time.time() - start_time < timeout_seconds:
        comments = github.get_issue_comments(owner, repo, pr_number)
        comments.sort(key=lambda item: item.get("id", 0))

        for comment in comments:
            comment_id = int(comment.get("id", 0))
            if comment_id <= instruction_comment_id:
                continue
            if comment_id in seen_comment_ids:
                continue
            seen_comment_ids.add(comment_id)

            body = comment.get("body", "")
            decision = _parse_decision(body, step)
            if not decision:
                continue

            reviewer = ((comment.get("user") or {}).get("login")) or "unknown"
            db.save_approval(pr_id=pr_id, step=step, decision=decision, reviewer=reviewer)
            print(f"[approval] Step {step} {decision} by {reviewer}")
            return ApprovalDecision(
                step=step,
                decision=decision,
                reviewer=reviewer,
                comment_id=comment_id,
            )

        time.sleep(poll_interval)

    raise TimeoutError(f"Timed out waiting for approval decision for step {step}.")


def require_approval(
    github: GitHubClient,
    db: ReviewDatabase,
    pr_id: str,
    owner: str,
    repo: str,
    pr_number: int,
    step: int,
) -> ApprovalDecision:
    decision = wait_for_approval(
        github=github,
        db=db,
        pr_id=pr_id,
        owner=owner,
        repo=repo,
        pr_number=pr_number,
        step=step,
    )
    if decision.decision == "rejected":
        raise ApprovalRejectedError(f"Pipeline rejected at step {step} by {decision.reviewer}.")
    return decision
