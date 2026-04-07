import base64
import os

from github import Github

BOT_MARKER = "<!-- PR_REVIEW_BOT -->"


def get_client():
    return Github(os.getenv("GITHUB_TOKEN"))


def get_repo():
    return get_client().get_repo(os.getenv("GITHUB_REPOSITORY"))


def get_pr(pr_number):
    return get_repo().get_pull(pr_number)


def _agent_marker(agent_name):
    return f"<!-- PR_BOT_AGENT:{agent_name} -->"


def _data_marker(agent_name):
    return f"<!-- PR_BOT_DATA:{agent_name}:"


def post_agent_box(pr, agent_name, content, raw_data=None):
    marker = _agent_marker(agent_name)
    for comment in pr.get_issue_comments():
        if marker in comment.body:
            return False

    hidden = ""
    if raw_data is not None:
        encoded = base64.b64encode(raw_data.encode("utf-8")).decode("utf-8")
        hidden = f"\n{_data_marker(agent_name)}{encoded}-->"

    pr.create_issue_comment(f"{BOT_MARKER}\n{marker}{hidden}\n{content}")
    return True


def read_all_outputs(pr, agent_names):
    results = {name: None for name in agent_names}
    remaining = set(agent_names)

    for comment in pr.get_issue_comments():
        if not remaining:
            break
        for name in list(remaining):
            marker = _agent_marker(name)
            if marker not in comment.body:
                continue
            data_prefix = _data_marker(name)
            for line in comment.body.splitlines():
                if line.startswith(data_prefix):
                    encoded = line[len(data_prefix) :].rstrip("-->").strip()
                    try:
                        results[name] = base64.b64decode(encoded.encode("utf-8")).decode("utf-8")
                    except Exception:
                        results[name] = None
                    break
            remaining.discard(name)

    return results


def post_comment(pr, content):
    pr.create_issue_comment(f"{BOT_MARKER}\n{content}")
