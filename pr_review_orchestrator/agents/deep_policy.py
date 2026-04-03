from __future__ import annotations

import re

from db import ReviewDatabase


def run_deep_policy_agent(db: ReviewDatabase, pr_id: str, ingestion_output: dict) -> dict:
    violations: list[str] = []
    files = ingestion_output.get("files", [])
    filenames = [item.get("filename", "") for item in files]

    for filename in filenames:
        if re.search(r"[A-Z]", filename.split("/")[-1]) and not filename.endswith((".md", ".json", ".yaml", ".yml")):
            violations.append(f"Naming policy warning: `{filename}` is not snake_case.")

    has_test_change = any(
        name.startswith("tests/") or "/tests/" in name or name.endswith(("_test.py", "test_.py")) or "test" in name
        for name in filenames
    )
    if not has_test_change:
        violations.append("Test presence warning: no test files were changed in this PR.")

    for file_info in files:
        filename = file_info.get("filename", "unknown")
        patch = file_info.get("patch") or ""
        lower_patch = patch.lower()
        if "verify=false" in lower_patch:
            violations.append(f"Security warning in `{filename}`: TLS verification disabled.")
        if "md5(" in lower_patch:
            violations.append(f"Security warning in `{filename}`: MD5 usage detected.")
        if "shell=true" in lower_patch:
            violations.append(f"Security warning in `{filename}`: subprocess shell=True detected.")
        if "token =" in lower_patch or "private_key =" in lower_patch:
            violations.append(f"Security warning in `{filename}`: potential hardcoded credential detected.")

    output = {
        "violations": violations,
        "status": "pass" if not violations else "warn",
    }
    db.save_agent_output(pr_id=pr_id, agent_name="deep_policy", output=output)
    print(f"[deep_policy] Identified {len(violations)} deeper policy warnings")
    return output
