from __future__ import annotations

import unittest

from app.github import build_pull_request_context, parse_github_comment_event, verify_github_signature


class GitHubHelpersTests(unittest.TestCase):
    def test_verify_github_signature(self) -> None:
        body = b'{"zen":"ship it"}'
        secret = "topsecret"
        valid_header = "sha256=c8c3ca6253eb1a321d787d26ccdccb889edf1679d81c6ea18424bc62cbb62786"
        self.assertTrue(verify_github_signature(body, valid_header, secret))
        self.assertFalse(verify_github_signature(body, "sha256=bad", secret))

    def test_build_pull_request_context(self) -> None:
        payload = {
            "repository": {"full_name": "acme/api"},
            "pull_request": {
                "number": 42,
                "title": "Add caching",
                "body": "Adds cache support.",
                "base": {"ref": "main"},
                "head": {"ref": "feature/cache"},
                "user": {"login": "alice"},
            },
        }
        files = [{"filename": "app/cache.py", "patch": "CACHE_TTL = 60", "changes": 12}]
        pr = build_pull_request_context(payload, files)
        self.assertEqual(pr.pr_number, 42)
        self.assertEqual(pr.repository, "acme/api")
        self.assertEqual(pr.file_names, ["app/cache.py"])

    def test_parse_github_comment_event(self) -> None:
        payload = {
            "repository": {"full_name": "acme/api"},
            "issue": {"number": 42, "pull_request": {"url": "https://api.github.com/repos/acme/api/pulls/42"}},
            "comment": {"body": "/approve-step 3", "user": {"login": "reviewer"}},
        }
        comment = parse_github_comment_event(payload)
        self.assertEqual(comment["repository"], "acme/api")
        self.assertEqual(comment["pr_number"], 42)
        self.assertEqual(comment["body"], "/approve-step 3")


if __name__ == "__main__":
    unittest.main()
