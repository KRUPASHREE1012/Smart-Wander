from __future__ import annotations

from db import ReviewDatabase


def run_summarizer_agent(db: ReviewDatabase, pr_id: str, ingestion_output: dict) -> dict:
    files = ingestion_output.get("files", [])
    file_names = [item["filename"] for item in files[:5]]
    changed_files = int(ingestion_output.get("changed_files", len(files)))
    additions = int(ingestion_output.get("additions", 0))
    deletions = int(ingestion_output.get("deletions", 0))

    if file_names:
        sample_files = ", ".join(file_names)
    else:
        sample_files = "no text patches were returned by GitHub"

    overview = (
        f"This PR updates {changed_files} file(s) with {additions} addition(s) and {deletions} deletion(s). "
        f"Primary touch points include {sample_files}."
    )

    output = {
        "overview": overview,
        "key_changes": file_names,
    }
    db.save_agent_output(pr_id=pr_id, agent_name="summarizer", output=output)
    print("[summarizer] Generated PR overview")
    return output
