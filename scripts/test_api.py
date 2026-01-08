"""
GitHub API Token Tester
Test GitHub token permissions for accessing public repository Issues and Patches.
"""

import requests
from typing import Tuple, Optional

# Configure your GitHub Token (replace with your actual token)
GITHUB_TOKEN = "YOUR_GITHUB_TOKEN"
# GitHub API base URL
BASE_URL = "https://api.github.com"
# Request headers (with token for authentication)
HEADERS = {
    "Authorization": f"token {GITHUB_TOKEN}",
    "Accept": "application/vnd.github.v3+json"
}


def test_issue_access(owner: str, repo: str) -> Tuple[bool, Optional[str]]:
    """
    Test if we can access a repository's public issue list.
    
    Args:
        owner: Repository owner (username/organization)
        repo: Repository name
    
    Returns:
        Tuple of (success, message)
    """
    url = f"{BASE_URL}/repos/{owner}/{repo}/issues"
    params = {"state": "open", "per_page": 5}
    try:
        response = requests.get(url, headers=HEADERS, params=params, timeout=10)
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
        if response.status_code == 401:
            error_msg += " (Invalid token or insufficient permissions)"
        elif response.status_code == 403:
            error_msg += " (Rate limit exceeded or token banned)"
        elif response.status_code == 404:
            error_msg += " (Repository not found or inaccessible)"
        return False, error_msg


def test_patch_access(owner: str, repo: str, pull_number: int) -> Tuple[bool, Optional[str]]:
    """
    Test if we can access a PR's patch (diff content).
    
    Args:
        owner: Repository owner
        repo: Repository name
        pull_number: PR number (must be a public PR)
    
    Returns:
        Tuple of (success, message)
    """
    url = f"{BASE_URL}/repos/{owner}/{repo}/pulls/{pull_number}.patch"
    try:
        response = requests.get(url, headers=HEADERS, timeout=10)
        response.raise_for_status()
        patch_content = response.text
        preview = patch_content[:500].strip() + "..." if len(patch_content) > 500 else patch_content.strip()
        return True, f"Successfully fetched {owner}/{repo} PR #{pull_number} patch (preview):\n{preview}"
    except requests.exceptions.RequestException as e:
        error_msg = f"Failed to fetch {owner}/{repo} PR #{pull_number} patch: {str(e)}"
        if response.status_code == 401:
            error_msg += " (Invalid token or insufficient permissions)"
        elif response.status_code == 403:
            error_msg += " (Rate limit exceeded or token banned)"
        elif response.status_code == 404:
            error_msg += " (Repository/PR not found or inaccessible)"
        return False, error_msg


def run_all_tests():
    """Run all test cases."""
    # Test case configuration: (owner, repo, test PR number)
    test_cases = [
        ("octocat", "Hello-World", 1357),
        ("numpy", "numpy", 26000),
        ("tiangolo", "fastapi", 10000)
    ]

    print("=" * 80)
    print("GitHub Token Test (Testing public repo Issue and Patch access)")
    print(f"Token: {GITHUB_TOKEN[:10]}*** (partially hidden)")
    print("=" * 80 + "\n")

    for idx, (owner, repo, pr_num) in enumerate(test_cases, 1):
        print(f"[Test Case {idx}] {owner}/{repo}")
        print("-" * 60)

        # Test Issue access
        issue_success, issue_msg = test_issue_access(owner, repo)
        print(f"1. Issue Access Test: {'PASS' if issue_success else 'FAIL'}")
        print(f"   Details: {issue_msg}\n")

        # Test Patch access
        patch_success, patch_msg = test_patch_access(owner, repo, pr_num)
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
    if GITHUB_TOKEN == "your_github_token_here":
        print("Error: Please replace GITHUB_TOKEN with your actual GitHub Token!")
        print("Get token at: https://github.com/settings/tokens (no permissions needed for public access)")
    else:
        run_all_tests()
