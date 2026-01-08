"""
GitHub API Token Tester
Test GitHub token permissions for accessing public repository Issues and Patches.
"""

from __future__ import annotations

import os
import requests
from typing import Optional, Tuple

# GitHub API base URL
BASE_URL = "https://api.github.com"

DEFAULT_TIMEOUT_SEC = 10


def _headers(token: str) -> dict[str, str]:
    """Build GitHub API headers."""
    headers: dict[str, str] = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
        headers["X-GitHub-Api-Version"] = "2022-11-28"
    return headers


def test_issue_access(owner: str, repo: str, token: str) -> Tuple[bool, Optional[str]]:
    """
    Test if we can access a repository's public issue list.
    
    Args:
        owner: Repository owner (username/organization)
        repo: Repository name
        token: GitHub token (recommended to avoid anonymous rate limits)
    
    Returns:
        Tuple of (success, message)
    """
    url = f"{BASE_URL}/repos/{owner}/{repo}/issues"
    params = {"state": "open", "per_page": 5}
    try:
        response = requests.get(url, headers=_headers(token), params=params, timeout=DEFAULT_TIMEOUT_SEC)
        response.raise_for_status()
        issues = response.json()
        if isinstance(issues, list) and len(issues) > 0:
            return True, f"Successfully fetched {owner}/{repo} issues (first 5):\n" + "\n".join(
                [f"- Issue #{issue['number']}: {issue['title']}" for issue in issues[:3]]
            )
        else:
            return True, f"{owner}/{repo} has no open issues"
    except requests.exceptions.RequestException as e:
        error_msg = f"Failed to fetch {owner}/{repo} issues: {str(e)}"
        status_code = getattr(getattr(e, "response", None), "status_code", None)
        if status_code == 401:
            error_msg += " (Invalid token or insufficient permissions)"
        elif status_code == 403:
            error_msg += " (Rate limit exceeded or token banned)"
        elif status_code == 404:
            error_msg += " (Repository not found or inaccessible)"
        return False, error_msg


def _get_one_pr_number(owner: str, repo: str, token: str) -> Tuple[Optional[int], Optional[str]]:
    """Get a PR number (state=all) to test patch access without hardcoding PR ids."""
    url = f"{BASE_URL}/repos/{owner}/{repo}/pulls"
    params = {"state": "all", "per_page": 1}
    try:
        response = requests.get(url, headers=_headers(token), params=params, timeout=DEFAULT_TIMEOUT_SEC)
        response.raise_for_status()
        prs = response.json()
        if isinstance(prs, list) and prs:
            return int(prs[0]["number"]), None
        return None, "No PRs found"
    except requests.exceptions.RequestException as e:
        status_code = getattr(getattr(e, "response", None), "status_code", None)
        return None, f"Failed to fetch PR list: {str(e)} (status={status_code})"


def test_patch_access(owner: str, repo: str, pull_number: int, token: str) -> Tuple[bool, Optional[str]]:
    """
    Test if we can access a PR's patch (diff content).
    
    Args:
        owner: Repository owner
        repo: Repository name
        pull_number: PR number (must be a public PR)
        token: GitHub token (recommended)
    
    Returns:
        Tuple of (success, message)
    """
    url = f"{BASE_URL}/repos/{owner}/{repo}/pulls/{pull_number}.patch"
    try:
        response = requests.get(url, headers=_headers(token), timeout=DEFAULT_TIMEOUT_SEC)
        response.raise_for_status()
        patch_content = response.text
        preview = patch_content[:500].strip() + "..." if len(patch_content) > 500 else patch_content.strip()
        return True, f"Successfully fetched {owner}/{repo} PR #{pull_number} patch (preview):\n{preview}"
    except requests.exceptions.RequestException as e:
        error_msg = f"Failed to fetch {owner}/{repo} PR #{pull_number} patch: {str(e)}"
        status_code = getattr(getattr(e, "response", None), "status_code", None)
        if status_code == 401:
            error_msg += " (Invalid token or insufficient permissions)"
        elif status_code == 403:
            error_msg += " (Rate limit exceeded or token banned)"
        elif status_code == 404:
            error_msg += " (Repository/PR not found or inaccessible)"
        return False, error_msg


def run_all_tests():
    """Run all test cases."""
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if not token:
        print("Error: Please set GITHUB_TOKEN env var before running this test.")
        print("Example (PowerShell):  $env:GITHUB_TOKEN = \"ghp_xxx\"")
        print("Example (bash):       export GITHUB_TOKEN=ghp_xxx")
        return

    # Test case configuration: (owner, repo, test PR number)
    test_cases = [
        ("numpy", "numpy"),
        ("tiangolo", "fastapi"),
        ("psf", "requests"),
    ]

    print("=" * 80)
    print("GitHub Token Test (Testing public repo Issue and Patch access)")
    print(f"Token: {token[:8]}*** (partially hidden)")
    print("=" * 80 + "\n")

    for idx, (owner, repo) in enumerate(test_cases, 1):
        print(f"[Test Case {idx}] {owner}/{repo}")
        print("-" * 60)

        # Test Issue access
        issue_success, issue_msg = test_issue_access(owner, repo, token)
        print(f"1. Issue Access Test: {'PASS' if issue_success else 'FAIL'}")
        print(f"   Details: {issue_msg}\n")

        # Test Patch access
        pr_num, pr_err = _get_one_pr_number(owner, repo, token)
        if pr_num is None:
            print("2. Patch Access Test: SKIP")
            print(f"   Details: {pr_err}\n")
        else:
            patch_success, patch_msg = test_patch_access(owner, repo, pr_num, token)
            print(f"2. Patch Access Test (PR #{pr_num}): {'PASS' if patch_success else 'FAIL'}")
            print(f"   Details: {patch_msg}\n")

        print("-" * 60 + "\n")

    print("=" * 80)
    print("Test Summary:")
    print("- All tests passed: Token can access public repo Issues and Patches")
    print("- Some failed (401): Token is invalid or expired, please regenerate")
    print("- Some failed (403): Rate limit exceeded (60/hour without auth, 5000/hour with auth)")
    print("- Some failed (404): PR/repo may have been deleted, try different PR numbers")
    print("=" * 80)


if __name__ == "__main__":
    run_all_tests()
