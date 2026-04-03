from __future__ import annotations

import re

from db import ReviewDatabase


def run_reviewer_agent(db: ReviewDatabase, pr_id: str, ingestion_output: dict) -> dict:
    findings: list[dict[str, str]] = []
    request_call_pattern = re.compile(r"requests\.(get|post|put|delete|patch)\(", re.IGNORECASE)

    for file_info in ingestion_output.get("files", []):
        filename = file_info.get("filename", "unknown")
        patch = file_info.get("patch") or ""
        lower_patch = patch.lower()

        if request_call_pattern.search(patch) and "timeout=" not in patch:
            findings.append(
                {
                    "type": "missing parameters",
                    "file": filename,
                    "issue": "HTTP request call is missing a timeout parameter.",
                }
            )
        if "subprocess.run(" in patch and "check=" not in patch:
            findings.append(
                {
                    "type": "missing parameters",
                    "file": filename,
                    "issue": "subprocess.run call is missing an explicit check parameter.",
                }
            )
        if "except Exception" in patch or "except:" in patch:
            findings.append(
                {
                    "type": "bad pattern",
                    "file": filename,
                    "issue": "Broad exception handling detected.",
                }
            )
        if "print(" in patch:
            findings.append(
                {
                    "type": "bad pattern",
                    "file": filename,
                    "issue": "Debug print statement detected in code changes.",
                }
            )
        if "eval(" in patch or "exec(" in patch:
            findings.append(
                {
                    "type": "bad pattern",
                    "file": filename,
                    "issue": "Dynamic code execution pattern detected.",
                }
            )
        if "password =" in lower_patch or "secret_key =" in lower_patch or "api_key =" in lower_patch:
            findings.append(
                {
                    "type": "bad pattern",
                    "file": filename,
                    "issue": "Possible hardcoded secret detected.",
                }
            )

    output = {
        "issues": findings,
        "issue_count": len(findings),
    }
    db.save_agent_output(pr_id=pr_id, agent_name="reviewer", output=output)
    print(f"[reviewer] Identified {len(findings)} code issues")
    return output
