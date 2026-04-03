from __future__ import annotations

import os

from db import ReviewDatabase


def run_early_policy_agent(db: ReviewDatabase, pr_id: str, ingestion_output: dict) -> dict:
    violations: list[str] = []
    max_changes = int(os.getenv("EARLY_POLICY_MAX_CHANGES", "800"))
    description = ingestion_output.get("description", "").strip()
    total_changes = int(ingestion_output.get("additions", 0)) + int(ingestion_output.get("deletions", 0))

    if not description:
        violations.append("Pull request description is missing.")
    if total_changes > max_changes:
        violations.append(
            f"Pull request size is {total_changes} changed lines, which exceeds the threshold of {max_changes}."
        )

    output = {
        "violations": violations,
        "total_changes": total_changes,
        "threshold": max_changes,
        "status": "pass" if not violations else "warn",
    }
    db.save_agent_output(pr_id=pr_id, agent_name="early_policy", output=output)
    print(f"[early_policy] Found {len(violations)} policy warnings")
    return output
