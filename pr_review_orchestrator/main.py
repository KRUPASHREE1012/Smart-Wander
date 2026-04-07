import json
import os
import sys
import time

sys.path.append(os.getcwd())

from approval import check_qa_comment
from db import get_state, init_db, update_state
from github_client import _agent_marker, get_pr, post_agent_box, post_comment, read_all_outputs

from agents import (
    approval_step_3,
    approval_step_8,
    ask,
    coordinator,
    deep_policy,
    early_policy,
    ingestion,
    reviewer,
    summarizer,
)

DELAY = 2


def _already_posted(pr, agent_name):
    marker = _agent_marker(agent_name)
    return any(marker in comment.body for comment in pr.get_issue_comments())


def post_box(pr, agent_name, content, raw_data=None):
    if not _already_posted(pr, agent_name):
        post_agent_box(pr, agent_name, content, raw_data=raw_data)
        time.sleep(DELAY)


def post_new(pr, content):
    post_comment(pr, content)
    time.sleep(DELAY)


def load_cached_outputs(pr):
    outputs = read_all_outputs(pr, ["summary", "review", "deep_policy", "ask"])
    review_raw = outputs.get("review")
    review_data = json.loads(review_raw) if review_raw else {"HIGH": [], "MEDIUM": [], "LOW": []}
    return {
        "summary": outputs.get("summary") or "",
        "review": review_data,
        "deep_policy": outputs.get("deep_policy") or "",
        "ask_agent": outputs.get("ask") or "",
    }


def main():
    init_db()

    pr_number = int(os.getenv("PR_NUMBER", "0"))
    if not pr_number:
        raise ValueError("PR_NUMBER is required.")

    pr = get_pr(pr_number)
    state_step, status = get_state(pr)

    if state_step >= 8 and status == "running":
        return 0

    if status == "rejected":
        early_result = early_policy.run(pr)
        stage = "Step 3 (Early Policy)" if state_step < 8 else "Step 8 (Final Approval)"
        post_new(pr, coordinator.build_rejection_summary(stage, {"early_policy": early_result}))
        return 0

    if status == "qa":
        if state_step >= 8:
            return 0

        ingested = ingestion.run(pr)
        diff = ingested["diff"]
        qa_status, payload = check_qa_comment(pr)

        if qa_status == "approved":
            data = load_cached_outputs(pr)
            update_state(pr, 8, "running")
            post_new(pr, coordinator.build_approval_summary(data))
        elif qa_status == "rejected":
            data = load_cached_outputs(pr)
            update_state(pr, 8, "rejected")
            post_new(pr, coordinator.build_rejection_summary("Step 8 (Final Approval)", data))
        elif qa_status == "done":
            post_new(pr, coordinator.format_qa_done(payload))
            update_state(pr, 3, "qa")
            post_box(pr, "approval_step_8", coordinator.format_waiting_approval(8))
        elif qa_status == "question":
            answer = ask.answer(payload, diff)
            post_new(pr, coordinator.format_qa_answer(payload, answer))
        return 0

    ingested = ingestion.run(pr)
    diff = ingested["diff"]
    post_box(pr, "ingestion", coordinator.format_ingestion(ingested))

    early_result = early_policy.run(pr)
    post_box(pr, "early_policy", coordinator.format_early_policy(early_result))

    approved_3, message_3 = approval_step_3.run(pr)
    if not approved_3:
        if "Rejected" in message_3:
            post_new(pr, coordinator.build_rejection_summary("Step 3 (Early Policy)", {"early_policy": early_result}))
        else:
            post_box(pr, "approval_step_3", coordinator.format_waiting_approval(3))
        return 0

    approver_3 = message_3.split("by ", 1)[-1] if "by " in message_3 else "reviewer"
    post_box(pr, "approval_step_3", coordinator.format_approval_granted(3, approver_3))

    summary = summarizer.run(diff)
    post_box(pr, "summary", coordinator.format_summary(summary), raw_data=summary)

    review = reviewer.run(diff)
    post_box(pr, "review", coordinator.format_review(review), raw_data=json.dumps(review))

    deep_policy_result = deep_policy.run(diff)
    post_box(pr, "deep_policy", coordinator.format_deep_policy(deep_policy_result), raw_data=deep_policy_result)

    questions = ask.run(diff)
    post_box(pr, "ask", coordinator.format_ask_agent(questions), raw_data=questions)

    update_state(pr, 3, "qa")
    return 0


if __name__ == "__main__":
    sys.exit(main())
