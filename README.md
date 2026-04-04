# Multi-Agent PR Review Orchestrator

Production-ready GitHub Actions project that reviews real pull requests, pauses for human approval at step 3 and step 8, persists agent outputs in SQLite, and posts review comments directly into the GitHub PR UI.

<!-- Test change for PR workflow -->

## Folder Structure

```text
.
|-- .env.example
|-- .github/
|   `-- workflows/
|       `-- pr-review.yml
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
|-- requirements.txt
`-- review.db
```

## Setup

1. Create a GitHub repository and push this project.
2. Copy `.env.example` to `.env` for local runs if you want to test outside GitHub Actions.
3. Ensure the repository allows GitHub Actions to write pull request comments.
4. The workflow uses the built-in `GITHUB_TOKEN`, so no personal access token is required for same-repo pull requests.

## Required Repository Settings

- `Settings -> Actions -> General -> Workflow permissions`
- Enable `Read and write permissions`
- Allow GitHub Actions to create and approve pull requests only if your org policy requires it

## Environment Variables

The workflow already injects the important runtime values. These variables can be overridden if needed:

```env
GITHUB_TOKEN=
GITHUB_API_URL=https://api.github.com
REVIEW_DB_PATH=review.db
APPROVAL_POLL_INTERVAL=10
APPROVAL_TIMEOUT_SECONDS=1800
EARLY_POLICY_MAX_CHANGES=800
```

## Local Run

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python main.py
```

For local execution you must set:

```env
GITHUB_TOKEN=your_token
GITHUB_REPOSITORY=owner/repo
PR_NUMBER=123
```

## Real PR Test

1. Push this project to your GitHub repository default branch.
2. Open a new pull request or push new commits to an existing pull request.
3. GitHub Actions starts automatically on `pull_request` `opened` and `synchronize`.
4. The workflow runs:
   1. Ingestion Agent
   2. Early Policy Agent
   3. Approval Agent
   4. Summarizer Agent
   5. Reviewer Agent
   6. Deep Policy Agent
   7. Ask Agent
   8. Approval Agent
   9. Coordinator Agent
5. When the first approval gate comment appears on the PR, respond in the PR conversation with:

```text
/approve-step 3
```

or

```text
/reject-step 3
```

6. If step 3 is approved, the pipeline continues and later waits for:

```text
/approve-step 8
```

or

```text
/reject-step 8
```

7. The final coordinator comment is posted directly on the PR in this format:

```markdown
## PR Review Summary
### Overview
...
### Code Issues
- ...
### Policy Violations
- ...
### Questions
- ...
### Risk Level
LOW / MEDIUM / HIGH
### Final Recommendation
APPROVE / CHANGES REQUIRED
```

## Notes

- `review.db` is created automatically during execution.
- The workflow uploads `review.db` as an artifact so you can inspect stored outputs after each run.
- Approval polling reads live PR comments from the GitHub REST API through `requests`.
