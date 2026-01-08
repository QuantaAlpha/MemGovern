"""
GitHub PR/Issue Scraper
Crawl GitHub PR data based on repository/PR information from CSV files.
"""

import argparse
import pandas as pd
import requests
import json
import os
import time
import logging
from pathlib import Path
from tqdm import tqdm
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# ================= Configuration =================
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "") 
CSV_PATH = os.environ.get("CSV_PATH", "./data/filtered_by_repo.csv")
OUTPUT_DIR = os.environ.get("OUTPUT_DIR", "./scraped_data")
LOG_FILE = os.environ.get("SCRAPER_LOG_FILE", "scraper.log")
CHUNK_SIZE = int(os.environ.get("SCRAPER_CHUNK_SIZE", 1000))
# =================================================


def setup_logging(log_file: str):
    """Configure logging to output to specified file."""
    logging.basicConfig(
        filename=log_file,
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s'
    )


def parse_args():
    parser = argparse.ArgumentParser(
        description="Crawl GitHub PR details based on repository/PR information from CSV."
    )
    parser.add_argument("--csv-path", default=CSV_PATH, help="Input CSV file path")
    parser.add_argument("--output-dir", default=OUTPUT_DIR, help="Output directory for results")
    parser.add_argument("--token", default=GITHUB_TOKEN, help="GitHub Token (default: GITHUB_TOKEN env var)")
    parser.add_argument("--chunk-size", type=int, default=CHUNK_SIZE, help="Number of rows to read per chunk")
    parser.add_argument("--max-rows", type=int, default=None, help="Maximum rows to process (for sampling/debugging)")
    parser.add_argument("--log-file", default=LOG_FILE, help="Log file path")
    return parser.parse_args()


class GitHubScraper:
    def __init__(self, token: str):
        self.token = token
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "Accept": "application/vnd.github+json"
        })
        
        # Configure retry strategy to handle network issues
        retries = Retry(total=3, backoff_factor=1, status_forcelist=[500, 502, 503, 504])
        self.session.mount('https://', HTTPAdapter(max_retries=retries))

    def _check_rate_limit(self, response):
        """Check API rate limit and sleep if necessary."""
        remaining = int(response.headers.get('X-RateLimit-Remaining', 1))
        reset_time = int(response.headers.get('X-RateLimit-Reset', 0))
        
        if remaining < 10:  # Reserve 10 requests as buffer
            sleep_time = reset_time - time.time() + 5  # Add 5 seconds buffer
            if sleep_time > 0:
                logging.warning(f"API rate limit reached. Sleeping for {sleep_time:.2f} seconds...")
                print(f"\n⚠️ Rate limit low, sleeping for {sleep_time:.0f} seconds...")
                time.sleep(sleep_time)

    def _get(self, url: str, is_patch: bool = False):
        """Wrapper for GET requests with rate limit handling and patch header switching."""
        headers = {}
        if is_patch:
            headers["Accept"] = "application/vnd.github.v3.patch"
        
        try:
            response = self.session.get(url, headers=headers)
            self._check_rate_limit(response)
            
            if response.status_code == 200:
                return response
            elif response.status_code == 404:
                logging.warning(f"404 Not Found: {url}")
                return None
            else:
                logging.error(f"Request failed: {url} | Status: {response.status_code}")
                return None
        except Exception as e:
            logging.error(f"Network error requesting {url}: {e}")
            return None

    def scrape_pr(self, owner: str, repo: str, pr_number: int, 
                  save_path_json: str, save_path_patch: str) -> bool:
        """Scrape all information for a single PR."""
        base_url = f"https://api.github.com/repos/{owner}/{repo}"
        full_data = {}

        # 1. Metadata
        resp = self._get(f"{base_url}/pulls/{pr_number}")
        if not resp:
            return False  # Skip if main data unavailable
        full_data['metadata'] = resp.json()

        # 2. Patch Content
        resp_patch = self._get(f"{base_url}/pulls/{pr_number}", is_patch=True)
        full_data['patch_content'] = resp_patch.text if resp_patch else None
        if full_data['patch_content']:
            with open(save_path_patch, "w", encoding="utf-8") as f:
                f.write(full_data['patch_content'])

        # 3. Commits
        resp = self._get(f"{base_url}/pulls/{pr_number}/commits?per_page=100")
        full_data['commits'] = resp.json() if resp else []

        # 4. Files
        resp = self._get(f"{base_url}/pulls/{pr_number}/files?per_page=100")
        full_data['files'] = resp.json() if resp else []

        # 5. Issue Comments
        resp = self._get(f"{base_url}/issues/{pr_number}/comments?per_page=100")
        full_data['discussion_comments'] = resp.json() if resp else []

        # 6. Review Comments
        resp = self._get(f"{base_url}/pulls/{pr_number}/comments?per_page=100")
        full_data['review_comments'] = resp.json() if resp else []

        # Save JSON
        with open(save_path_json, "w", encoding="utf-8") as f:
            json.dump(full_data, f, indent=4, ensure_ascii=False)
        
        return True


def process_row(scraper: GitHubScraper, row, output_dir: str):
    """Process a single row from the CSV."""
    try:
        # Parse repo info (format: "owner/repo")
        full_repo_name = row["repo"]
        if "/" not in full_repo_name:
            logging.error(f"Invalid repo format: {full_repo_name}")
            return
        
        owner, repo = full_repo_name.split("/")[:2]
        
        # Parse PR info
        try:
            pr_info = eval(row["pull_request"])
            pr_number = int(pr_info["number"])
        except Exception as e:
            logging.error(f"Failed to parse PR info for {full_repo_name}: {e}")
            return

        # Create output directory: output/owner/repo/
        repo_dir = os.path.join(output_dir, owner, repo)
        os.makedirs(repo_dir, exist_ok=True)

        json_path = os.path.join(repo_dir, f"{pr_number}.json")
        patch_path = os.path.join(repo_dir, f"{pr_number}.patch")

        # Resume support: skip if JSON file already exists
        if os.path.exists(json_path):
            return

        # Start scraping
        success = scraper.scrape_pr(owner, repo, pr_number, json_path, patch_path)
        if success:
            logging.info(f"Successfully scraped {full_repo_name} PR #{pr_number}")
        
    except Exception as e:
        logging.error(f"Unexpected error processing row: {e}")


def main():
    args = parse_args()
    setup_logging(args.log_file)

    token = args.token
    if not token:
        print("Error: GitHub Token not provided. Use --token or set GITHUB_TOKEN env var.")
        return

    csv_path = Path(args.csv_path)
    if not csv_path.exists():
        print(f"Error: File not found: {csv_path}")
        return

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"Starting data processing: CSV={csv_path}, Output={output_dir}, Chunk Size={args.chunk_size}")
    if args.max_rows:
        print(f"⚙️ Sampling only the first {args.max_rows} rows")

    scraper = GitHubScraper(token)
    processed_rows = 0
    max_rows = args.max_rows
    stop_flag = False

    chunk_iterator = pd.read_csv(csv_path, chunksize=args.chunk_size)
    
    for chunk_idx, df_chunk in enumerate(chunk_iterator):
        if stop_flag:
            break

        print(f"\nProcessing chunk {chunk_idx + 1} ({len(df_chunk)} rows)...")
        
        for _, row in tqdm(df_chunk.iterrows(), total=df_chunk.shape[0], unit="pr"):
            process_row(scraper, row, str(output_dir))
            processed_rows += 1

            if max_rows and processed_rows >= max_rows:
                stop_flag = True
                print(f"\n✅ Reached limit of {max_rows} records, stopping early.")
                break

    print(f"\nComplete: Processed {processed_rows} records, saved to {output_dir}")


if __name__ == "__main__":
    main()


