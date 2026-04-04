# Multi-Agent PR Review Orchestrator

This directory contains the isolated GitHub Actions pull request review system for `Smart-Wander`.

## Structure

```text
pr_review_orchestrator/
|-- .env.example
|-- agents/
|   |-- __init__.py
|   |-- ask.py
|   |-- coordinator.py
|   |-- deep_policy.py
|   |-- early_policy.py
|   |-- ingestion.py
|   |-- reviewer.py
|   `-- summarizer.py
|-- approval.py
|-- db.py
|-- github_client.py
|-- main.py
`-- requirements.txt
```

## Local execution

```bash
pip install -r pr_review_orchestrator/requirements.txt
python pr_review_orchestrator/main.py
```

Required environment variables:

```env
GITHUB_TOKEN=your_token
GITHUB_REPOSITORY=KRUPASHREE1012/Smart-Wander
PR_NUMBER=123
REVIEW_DB_PATH=pr_review_orchestrator/review.db
APPROVAL_POLL_INTERVAL=3
APPROVAL_TIMEOUT_SECONDS=600
```

## GitHub Actions

The repository workflow at `.github/workflows/pr-review.yml` runs this directory directly.
Each agent also posts its own JSON output as a PR comment so you can inspect stage-by-stage results without downloading the SQLite artifact.
