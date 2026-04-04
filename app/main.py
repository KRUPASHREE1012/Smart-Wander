from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.db import Database
from app.github import GitHubClient, parse_github_comment_event, parse_github_pr_event, parse_manual_pr_payload, verify_github_signature
from app.orchestrator import ReviewOrchestrator
from app.schemas import ApprovalDecisionPayload, CommentPayload, PipelineState, PullRequestPayload

app = FastAPI(title=settings.app_name, version="0.1.0")
db = Database()
db.init()
orchestrator = ReviewOrchestrator(db)
github_client = GitHubClient()

static_dir = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=static_dir), name="static")


@app.get("/", response_class=HTMLResponse)
def dashboard() -> str:
    return (static_dir / "index.html").read_text(encoding="utf-8")


@app.post("/api/pull-requests", response_model=PipelineState)
def create_pull_request(payload: PullRequestPayload) -> PipelineState:
    pr = parse_manual_pr_payload(payload.model_dump(by_alias=True))
    return PipelineState.model_validate(orchestrator.start(pr))


def maybe_post_github_comment(state: dict[str, object]) -> None:
    repository = state["repository"]
    pr_number = state["pr_number"]
    if not settings.github_token:
        return
    if state["status"] == "awaiting_human":
        step_number = state["awaiting_step"]
        body = (
            f"AI review pipeline is waiting for human approval at step {step_number}.\n\n"
            f"Reply with `/approve-step {step_number}` or `/reject-step {step_number}` to continue."
        )
        github_client.post_issue_comment(str(repository), int(pr_number), body)
        return
    if state["status"] == "halted":
        body = "AI review pipeline has been halted after a human rejection."
        github_client.post_issue_comment(str(repository), int(pr_number), body)
        return
    if state["status"] == "completed":
        outputs = state["outputs"]
        coordinator = next((item for item in outputs if item["agent_name"] == "coordinator_agent"), None)
        if coordinator:
            github_client.post_issue_comment(
                str(repository),
                int(pr_number),
                coordinator["output"]["review_comment"],
            )


@app.post("/api/github/webhook")
async def github_webhook(request: Request) -> JSONResponse:
    body = await request.body()
    signature = request.headers.get("X-Hub-Signature-256")
    if not verify_github_signature(body, signature, settings.webhook_secret):
        raise HTTPException(status_code=401, detail="Invalid webhook signature.")

    event = request.headers.get("X-GitHub-Event", "")
    payload = json.loads(body.decode("utf-8"))

    if event == "pull_request":
        if payload.get("action") not in {"opened", "synchronize", "reopened"}:
            return JSONResponse({"status": "ignored", "reason": "unsupported pull_request action"}, status_code=202)
        pr = parse_github_pr_event(payload, github_client)
        state = orchestrator.start(pr)
        maybe_post_github_comment(state)
        return JSONResponse(PipelineState.model_validate(state).model_dump())

    if event == "issue_comment":
        if payload.get("action") != "created" or "pull_request" not in payload.get("issue", {}):
            return JSONResponse({"status": "ignored", "reason": "not a PR comment"}, status_code=202)
        comment = parse_github_comment_event(payload)
        state = orchestrator.apply_comment(
            pr_number=comment["pr_number"],
            repository=comment["repository"],
            actor=comment["author"],
            body=comment["body"],
        )
        maybe_post_github_comment(state)
        return JSONResponse(PipelineState.model_validate(state).model_dump())

    return JSONResponse({"status": "ignored", "reason": f"unsupported event {event}"}, status_code=202)


@app.post("/api/comments", response_model=PipelineState)
def apply_comment(payload: CommentPayload) -> PipelineState:
    state = orchestrator.apply_comment(
        pr_number=payload.pr_number,
        repository=payload.repository,
        actor=payload.author,
        body=payload.body,
    )
    maybe_post_github_comment(state)
    return PipelineState.model_validate(state)


@app.post("/api/pull-requests/{repository:path}/{pr_number}/approval", response_model=PipelineState)
def approval(repository: str, pr_number: int, payload: ApprovalDecisionPayload) -> PipelineState:
    state = orchestrator.record_approval(
        pr_number=pr_number,
        repository=repository,
        step_number=payload.step_number,
        decision=payload.decision,
        actor=payload.actor,
        source=payload.source,
    )
    maybe_post_github_comment(state)
    return PipelineState.model_validate(state)


@app.get("/api/pull-requests", response_model=list[PipelineState])
def list_pull_requests() -> list[PipelineState]:
    return [PipelineState.model_validate(state) for state in orchestrator.list_states()]


@app.get("/api/pull-requests/{repository:path}/{pr_number}", response_model=PipelineState)
def get_pull_request(repository: str, pr_number: int) -> PipelineState:
    try:
        return PipelineState.model_validate(orchestrator.get_state(pr_number, repository))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
