def _box(agent, subtitle, body):
    return f"### {agent}\n*{subtitle}*\n\n---\n{body}\n"


def format_ingestion(result):
    return _box("INGESTION AGENT", "Pull Request Snapshot", result["metadata"])


def format_early_policy(result):
    return _box("EARLY POLICY AGENT", "Pre-Flight Checks", result)


def format_waiting_approval(step):
    body = (
        f"**STATUS:** Awaiting reviewer sign-off on Step {step}\n\n"
        f"| Action      | Command                |\n"
        f"|-------------|------------------------|\n"
        f"| To Continue | `/approve-step {step}` |\n"
        f"| To Halt     | `/reject-step {step}`  |"
    )
    return _box("APPROVAL AGENT", f"Waiting on Your Decision - Step {step}", body)


def format_approval_granted(step, user):
    return _box("APPROVAL AGENT", f"Step {step} Approved by {user}", "Pipeline continuing.")


def format_summary(result):
    return _box("SUMMARIZER AGENT", "What Changed", result)


def format_review(result):
    def render_items(items, show_fix):
        if not items:
            return "_None_"
        lines = []
        for idx, item in enumerate(items, 1):
            if isinstance(item, dict):
                lines.append(f"**{idx}.** {item.get('issue', '')}")
                if item.get("file"):
                    lines.append(f"   File: `{item['file']}`")
                if show_fix and item.get("fix"):
                    lines.append(f"   Fix:\n   ```\n   {item['fix']}\n   ```")
            else:
                lines.append(f"**{idx}.** {item}")
        return "\n".join(lines)

    high = result.get("HIGH", [])
    medium = result.get("MEDIUM", [])
    low = result.get("LOW", [])

    scorecard = (
        "| High | Medium | Low |\n"
        "|------|--------|-----|\n"
        f"| {len(high)}    | {len(medium)}      | {len(low)}   |\n"
    )

    body = (
        f"**Severity Summary**\n\n{scorecard}\n"
        "---\n\n"
        f"**HIGH SEVERITY**\n{render_items(high, show_fix=True)}\n\n"
        f"**MEDIUM SEVERITY**\n{render_items(medium, show_fix=True)}\n\n"
        f"**LOW SEVERITY**\n{render_items(low, show_fix=False)}"
    )
    return _box("REVIEWER AGENT", "Code Review Findings", body)


def format_deep_policy(result):
    return _box("DEEP POLICY AGENT", "Policy & Security Scan", result)


def _flatten_issues(items):
    return [item.get("issue", "") if isinstance(item, dict) else str(item) for item in items if item]


def _join(items, sep=", "):
    cleaned = [item.strip() for item in items if item.strip()]
    return sep.join(cleaned) if cleaned else ""


def _policy_prose(raw):
    if not raw or not raw.strip():
        return "No policy issues were detected."
    lines = [
        line.strip().lstrip("[CRITICALWARN]-* ").strip()
        for line in raw.splitlines()
        if line.strip()
    ]
    lines = [line for line in lines if line and line.lower() != "no issues found."]
    if not lines:
        return "No policy issues were detected."
    return "Policy checks flagged: " + "; ".join(lines) + "."


def build_approval_summary(data):
    summary = (data.get("summary") or "").replace("\n", " ").strip()
    deep_policy_result = (data.get("deep_policy") or "").strip()
    review = data.get("review") or {}

    high = review.get("HIGH", []) if isinstance(review, dict) else []
    medium = review.get("MEDIUM", []) if isinstance(review, dict) else []
    low = review.get("LOW", []) if isinstance(review, dict) else []

    if high:
        verdict_line = "Approved - high-severity findings should be resolved before the next deployment."
    elif medium:
        verdict_line = "Approved - no blocking issues, but medium-severity follow-up is recommended."
    else:
        verdict_line = "Approved - no critical or blocking issues found. Safe to merge."

    verdict = (
        "| Field   | Value |\n"
        "|---------|-------|\n"
        f"| Verdict | {verdict_line} |\n"
        "| Stage   | Step 8 - Final Review |\n"
        f"| Issues  | {len(high)} High, {len(medium)} Medium, {len(low)} Low |"
    )

    review_parts = []
    if high:
        review_parts.append(f"{len(high)} high-severity issue(s): {_join(_flatten_issues(high))}")
    if medium:
        review_parts.append(f"{len(medium)} medium-severity observation(s): {_join(_flatten_issues(medium))}")
    if low:
        review_parts.append(f"{len(low)} low-severity item(s): {_join(_flatten_issues(low))}")

    review_para = (
        "**Code review:** " + ". ".join(review_parts) + "."
        if review_parts
        else "**Code review:** No issues were identified in the diff."
    )
    change_para = f"**Changes:** {summary}" if summary else ""
    policy_para = f"**Policy:** {_policy_prose(deep_policy_result)}"

    body = "\n\n".join(part for part in [verdict, change_para, review_para, policy_para] if part)
    body += "\n\n---\n_Reviewed by PR Review Bot. Merge at your discretion._"
    return _box("COORDINATOR AGENT", "Review Complete, Approved", body)


def build_rejection_summary(stage, data):
    early_policy_result = (data.get("early_policy") or "").strip()
    summary = (data.get("summary") or "").replace("\n", " ").strip()
    deep_policy_result = (data.get("deep_policy") or "").strip()
    review = data.get("review") or {}

    high = review.get("HIGH", []) if isinstance(review, dict) else []
    medium = review.get("MEDIUM", []) if isinstance(review, dict) else []
    reasons = []

    if early_policy_result:
        for line in early_policy_result.splitlines():
            cleaned = line.strip().lstrip("[FAILWARN] ").strip()
            if cleaned:
                reasons.append(cleaned)

    for item in high:
        issue = item.get("issue", "") if isinstance(item, dict) else str(item)
        filename = item.get("file", "") if isinstance(item, dict) else ""
        text = issue + (f" (in `{filename}`)" if filename else "")
        if text.strip():
            reasons.append(text)

    if not high:
        for item in medium:
            issue = item.get("issue", "") if isinstance(item, dict) else str(item)
            if issue.strip():
                reasons.append(issue)

    for line in deep_policy_result.splitlines():
        cleaned = line.strip().lstrip("[CRITICALWARN]-* ").strip()
        if cleaned and cleaned.lower() != "no issues found.":
            reasons.append(cleaned)

    if reasons:
        if len(reasons) == 1:
            reason_sentence = f"This PR was rejected because {reasons[0].lower()}."
        else:
            joined = "; ".join(reason.rstrip(".") for reason in reasons[:-1])
            reason_sentence = f"This PR was rejected because of the following: {joined}; and {reasons[-1].rstrip('.')}."
    else:
        reason_sentence = "This PR was rejected at reviewer discretion."

    change_sentence = f" The PR {summary.lower()}" if summary else ""
    body = (
        f"This PR did not pass the review at **{stage}**.{change_sentence}\n\n"
        f"{reason_sentence}\n\n"
        "Please address the issues above, push a new commit, or reopen this PR to restart the review pipeline."
    )
    return _box("COORDINATOR AGENT", "Review Complete, Rejected", body)


def format_ask_agent(questions):
    lines = [line.strip() for line in questions.strip().splitlines() if line.strip()]
    formatted = []
    for idx, line in enumerate(lines, 1):
        clean = line.lstrip("0123456789.-) ").strip()
        formatted.append(f"**QUESTION {idx}**\n{clean}")

    body = (
        "_I've reviewed the diff and listed a few questions about the riskiest parts of this PR._\n\n"
        "---\n\n"
        "**Example Questions from the Review**\n\n"
        + "\n\n---\n\n".join(formatted)
        + "\n\n---\n\nHave your own question? Reply directly in the PR.\n\nType `/done` when you're ready to move to final approval."
    )
    return _box("ASK AGENT", "Questions About This PR", body)


def format_qa_answer(question, answer):
    return _box("ASK AGENT", "Here's What I Found", f"**Q:** {question}\n\n**A:** {answer}")


def format_qa_done(user):
    return _box("ASK AGENT", "Moving to Final Approval", f"Q&A complete. Thanks {user}. Proceeding to final approval.")
