from github_client import get_pr

BOT_MARKER = "<!-- PR_REVIEW_BOT -->"


def _human_comments(pr):
    return [comment for comment in pr.get_issue_comments() if BOT_MARKER not in comment.body]


def check_approval(pr_number, step):
    pr = get_pr(pr_number)
    comments = _human_comments(pr)
    if not comments:
        return None, None

    latest = comments[-1]
    body = latest.body.strip()
    user = latest.user.login

    if body.startswith(f"/approve-step {step}"):
        return "approved", user
    if body.startswith(f"/reject-step {step}"):
        return "rejected", user
    return None, None


def check_qa_comment(pr):
    all_comments = list(pr.get_issue_comments())
    if not all_comments:
        return None, None

    last_bot_idx = -1
    for idx, comment in enumerate(all_comments):
        if BOT_MARKER in comment.body:
            last_bot_idx = idx

    new_human = [
        comment for comment in all_comments[last_bot_idx + 1 :]
        if BOT_MARKER not in comment.body
    ]
    if not new_human:
        return None, None

    latest = new_human[-1]
    body = latest.body.strip()
    user = latest.user.login

    if body.startswith("/approve-step 8"):
        return "approved", user
    if body.startswith("/reject-step 8"):
        return "rejected", user
    if body.lower().startswith("/done"):
        return "done", user

    return "question", body
