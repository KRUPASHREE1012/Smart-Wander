from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any
from urllib import error, request

from app.config import settings

from app.models import PullRequestContext


class GitHubClient:
    def __init__(self, token: str | None = None, api_url: str | None = None) -> None:
        self.token = token or settings.github_token
        self.api_url = (api_url or settings.github_api_url).rstrip("/")

    def _headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "ai-pr-review-system",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def _request(self, method: str, url: str, payload: dict[str, Any] | None = None) -> Any:
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        req = request.Request(url, data=data, headers=self._headers(), method=method)
        try:
            with request.urlopen(req, timeout=30) as response:
                body = response.read().decode("utf-8")
                return json.loads(body) if body else None
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"GitHub API error {exc.code}: {detail}") from exc

    def fetch_pull_request(self, repository: str, pr_number: int) -> dict[str, Any]:
        return self._request("GET", f"{self.api_url}/repos/{repository}/pulls/{pr_number}")

    def fetch_pull_request_files(self, repository: str, pr_number: int) -> list[dict[str, Any]]:
        files: list[dict[str, Any]] = []
        page = 1
        while True:
            page_items = self._request(
                "GET",
                f"{self.api_url}/repos/{repository}/pulls/{pr_number}/files?per_page=100&page={page}",
            )
            if not page_items:
                break
            files.extend(page_items)
            if len(page_items) < 100:
                break
            page += 1
        return files

    def post_issue_comment(self, repository: str, issue_number: int, body: str) -> dict[str, Any]:
        return self._request(
            "POST",
            f"{self.api_url}/repos/{repository}/issues/{issue_number}/comments",
            {"body": body},
        )


def verify_github_signature(body: bytes, signature_header: str | None, secret: str | None) -> bool:
    if not secret:
        return True
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(f"sha256={expected}", signature_header)


def _normalize_github_files(files_payload: list[dict[str, Any]]) -> list[dict[str, Any]]:
    files = []
    for file in files_payload:
        additions = file.get("additions", 0)
        deletions = file.get("deletions", 0)
        files.append(
            {
                "filename": file["filename"],
                "status": file.get("status", "modified"),
                "patch": file.get("patch", ""),
                "additions": additions,
                "deletions": deletions,
                "changes": file.get("changes", additions + deletions),
            }
        )
    return files


def build_pull_request_context(payload: dict[str, Any], files_payload: list[dict[str, Any]]) -> PullRequestContext:
    pr = payload["pull_request"]
    return PullRequestContext(
        pr_number=pr["number"],
        repository=payload["repository"]["full_name"],
        title=pr["title"],
        description=pr.get("body", "") or "",
        base_branch=pr["base"]["ref"],
        head_branch=pr["head"]["ref"],
        author=pr["user"]["login"],
        files=_normalize_github_files(files_payload),
        comments=[],
    )


def parse_github_pr_event(payload: dict[str, Any], client: GitHubClient | None = None) -> PullRequestContext:
    pr = payload["pull_request"]
    files_payload = pr.get("files")
    if files_payload is None:
        github = client or GitHubClient()
        files_payload = github.fetch_pull_request_files(payload["repository"]["full_name"], pr["number"])
    return build_pull_request_context(payload, files_payload)


def parse_github_comment_event(payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "repository": payload["repository"]["full_name"],
        "pr_number": payload["issue"]["number"],
        "author": payload["comment"]["user"]["login"],
        "body": payload["comment"]["body"],
    }


def parse_manual_pr_payload(payload: dict[str, Any]) -> PullRequestContext:
    return PullRequestContext(
        pr_number=payload["pr_number"],
        repository=payload["repository"],
        title=payload["title"],
        description=payload.get("description", ""),
        base_branch=payload["base_branch"],
        head_branch=payload["head_branch"],
        author=payload["author"],
        files=payload["files"],
        comments=[],
    )
