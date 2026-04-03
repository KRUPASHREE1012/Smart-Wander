from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import requests


class GitHubClient:
    def __init__(self, token: str, api_url: str = "https://api.github.com") -> None:
        if not token:
            raise ValueError("GITHUB_TOKEN is required.")
        self.api_url = api_url.rstrip("/")
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "multi-agent-pr-review-orchestrator",
            }
        )

    def _request(self, method: str, path: str, **kwargs: Any) -> requests.Response:
        url = f"{self.api_url}{path}"
        response = self.session.request(method=method, url=url, timeout=30, **kwargs)
        if response.status_code >= 400:
            raise RuntimeError(
                f"GitHub API request failed: {method} {path} -> {response.status_code} {response.text}"
            )
        return response

    def get_pull_request(self, owner: str, repo: str, pr_number: int) -> dict[str, Any]:
        return self._request("GET", f"/repos/{owner}/{repo}/pulls/{pr_number}").json()

    def get_pull_request_files(self, owner: str, repo: str, pr_number: int) -> list[dict[str, Any]]:
        files: list[dict[str, Any]] = []
        page = 1
        while True:
            response = self._request(
                "GET",
                f"/repos/{owner}/{repo}/pulls/{pr_number}/files",
                params={"per_page": 100, "page": page},
            )
            batch = response.json()
            files.extend(batch)
            if len(batch) < 100:
                break
            page += 1
        return files

    def get_issue_comments(self, owner: str, repo: str, issue_number: int) -> list[dict[str, Any]]:
        comments: list[dict[str, Any]] = []
        page = 1
        while True:
            response = self._request(
                "GET",
                f"/repos/{owner}/{repo}/issues/{issue_number}/comments",
                params={"per_page": 100, "page": page},
            )
            batch = response.json()
            comments.extend(batch)
            if len(batch) < 100:
                break
            page += 1
        return comments

    def post_issue_comment(self, owner: str, repo: str, issue_number: int, body: str) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/repos/{owner}/{repo}/issues/{issue_number}/comments",
            json={"body": body},
        ).json()

    def read_pr_bundle(self, owner: str, repo: str, pr_number: int) -> dict[str, Any]:
        pr = self.get_pull_request(owner, repo, pr_number)
        files = self.get_pull_request_files(owner, repo, pr_number)
        combined_diff = "\n\n".join(
            f"File: {item['filename']}\n{item.get('patch', '(binary or large diff omitted by GitHub)')}"
            for item in files
        )
        return {
            "repository": f"{owner}/{repo}",
            "owner": owner,
            "repo": repo,
            "pr_number": pr_number,
            "title": pr.get("title", ""),
            "description": pr.get("body") or "",
            "author": (pr.get("user") or {}).get("login", "unknown"),
            "base_branch": (pr.get("base") or {}).get("ref", ""),
            "head_branch": (pr.get("head") or {}).get("ref", ""),
            "state": pr.get("state", ""),
            "html_url": pr.get("html_url", ""),
            "changed_files": pr.get("changed_files", 0),
            "additions": pr.get("additions", 0),
            "deletions": pr.get("deletions", 0),
            "files": files,
            "diff": combined_diff,
        }


def load_github_context() -> tuple[str, str, int]:
    repository = os.getenv("GITHUB_REPOSITORY", "").strip()
    if repository and "/" in repository:
        owner, repo = repository.split("/", 1)
    else:
        owner = ""
        repo = ""

    pr_number_raw = os.getenv("PR_NUMBER", "").strip()
    if pr_number_raw:
        return owner, repo, int(pr_number_raw)

    event_path = os.getenv("GITHUB_EVENT_PATH", "").strip()
    if not event_path:
        raise ValueError("PR_NUMBER or GITHUB_EVENT_PATH must be set.")

    event = json.loads(Path(event_path).read_text(encoding="utf-8"))
    repo_info = event.get("repository") or {}
    owner = ((repo_info.get("owner") or {}).get("login") or owner).strip()
    repo = (repo_info.get("name") or repo).strip()
    pr = event.get("pull_request") or {}
    pr_number = pr.get("number") or event.get("number")
    if not owner or not repo or not pr_number:
        raise ValueError("Unable to determine owner, repo, or PR number from GitHub context.")
    return owner, repo, int(pr_number)
