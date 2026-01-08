#!/usr/bin/env python3
"""
issue_search_rag - Client tool for searching patches via local ChromaDB service.

Features:
- Connects to localhost:9012
- Accepts a natural language query.
- Returns top-k matching patches with diff previews.
- Zero third-party dependencies: uses urllib instead of requests
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from typing import Optional, Dict, Any

DEFAULT_SERVICE_URL = "http://localhost:9012/search"
SERVICE_URL_ENV = "ISSUE_SEARCH_RAG_URL"
TOPK_ENV = "ISSUE_SEARCH_RAG_DEFAULT_TOPK"
TOPK_MIN, TOPK_MAX = 1, 10


def search_service(query: str, topk: int = 3) -> Optional[Dict[str, Any]]:
    """Send search request to the local ChromaDB service (pure stdlib implementation)."""
    service_url = os.environ.get(SERVICE_URL_ENV, DEFAULT_SERVICE_URL)
    payload = json.dumps({"query": query, "topk": topk}).encode("utf-8")
    req = urllib.request.Request(
        service_url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            # Read and parse JSON
            result = json.load(resp)
            if result.get("success"):
                return result
            else:
                print(f"❌ Search failed: {result.get('error', 'Unknown error')}", file=sys.stderr)
                return None

    except urllib.error.HTTPError as e:
        print(f"❌ HTTP error: {e.code}", file=sys.stderr)
        return None
    except urllib.error.URLError as e:
        # Includes connection failure, port not listening, etc.
        print(f"❌ Cannot connect to service at {service_url}", file=sys.stderr)
        print("💡 Make sure the ChromaDB service is running on port 9012", file=sys.stderr)
        return None
    except Exception as e:
        print(f"❌ Error: {e}", file=sys.stderr)
        return None


# ---------------- Code below unchanged ---------------- #
def print_patch_preview(patch_content: str, max_lines: int = 8):
    """Format and print the patch content with coloring indicators."""
    if not patch_content:
        print("   (No patch content)")
        return

    lines = patch_content.split('\n')
    preview_lines = lines[:max_lines]

    for line in preview_lines:
        if line.startswith('+'):
            print(f"   🟢 {line}")
        elif line.startswith('-'):
            print(f"   🔴 {line}")
        else:
            print(f"   ⚪ {line}")

    if len(lines) > max_lines:
        print(f"   ... ({len(lines) - max_lines} more lines)")


def main() -> int:
    env_topk = os.environ.get(TOPK_ENV)
    topk_default = 3
    if env_topk:
        try:
            parsed = int(env_topk)
            if TOPK_MIN <= parsed <= TOPK_MAX:
                topk_default = parsed
        except ValueError:
            pass

    parser = argparse.ArgumentParser(
        prog="issue_search_rag",
        description="Search for relevant patches/issues using the local ChromaDB service."
    )
    parser.add_argument(
        "query",
        help="The issue description or search query"
    )
    parser.add_argument(
        "--topk",
        type=int,
        default=topk_default,
        choices=range(TOPK_MIN, TOPK_MAX + 1),
        help=f"Number of results to return ({TOPK_MIN}-{TOPK_MAX}, default: {topk_default})"
    )

    args = parser.parse_args()

    # Execute search
    result = search_service(args.query, args.topk)

    if not result:
        return 1

    # Display results
    total = result.get('total_results', 0)
    print(f"🔍 Search results for: \"{args.query}\"")
    print(f"📊 Found {total} results")
    print("=" * 60)

    results = result.get('results', [])
    if not results:
        print("❌ No relevant results found.")
        return 0

    for i, item in enumerate(results, 1):
        print(f"\n📋 Result {i}:")
        print(f"   Repo:       {item.get('repo', 'N/A')}")
        print(f"   File:       {item.get('file', 'N/A')}")
        print(f"   PR Number:  {item.get('pr_number', 'N/A')}")
        print(f"   Score:      {item.get('similarity_score', 0):.4f}")
        print(f"   Patch:      {item.get('patch', '')}")
        # print(f"   Patch Preview:")
        # print_patch_preview(item.get('patch', ''))
        print("-" * 50)

    return 0


if __name__ == "__main__":
    sys.exit(main())