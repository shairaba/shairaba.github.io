"""Apify actor entrypoint for the fully-unattended cloud path: download the
current published store straight from GitHub (so cli.py run's upsert logic
has a real baseline, not an empty one), run the nationwide sync, then
publish the result back via GitHub's Contents API - one authenticated PUT
of the single file that changed, not a git clone/commit/push inside the
container. Smaller, easier-to-audit surface than handing the actor real
git credentials and a full repo checkout.

Requires a GITHUB_TOKEN env var (an Apify secret in practice) - use a
fine-grained PAT scoped to just this one repo, Contents: Read and write
permission only. Without it, the run still scrapes but skips publishing
(the data would only exist inside this container's ephemeral filesystem).
"""

from __future__ import annotations

import base64
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from pokemon_events.sync import DEFAULT_MAX_RECORDS, SuspiciousEmptyFetchError, cmd_run

REPO = "shairaba/shairaba.github.io"
FILE_PATH_IN_REPO = "pokemon-events-italia/data/events.json"
RAW_URL = f"https://raw.githubusercontent.com/{REPO}/main/{FILE_PATH_IN_REPO}"
API_URL = f"https://api.github.com/repos/{REPO}/contents/{FILE_PATH_IN_REPO}"
LOCAL_STORE_PATH = Path("/app/data/events.json")

GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN")


def github_request(url: str, token: str, method: str = "GET", body: dict | None = None) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read())


def download_current_store() -> None:
    LOCAL_STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
    try:
        with urllib.request.urlopen(RAW_URL, timeout=30) as resp:
            LOCAL_STORE_PATH.write_bytes(resp.read())
        print(f"Downloaded current published store from {RAW_URL}")
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            print("No published store found yet - starting from empty.")
            LOCAL_STORE_PATH.write_text('{"schema_version":1,"last_synced_at":null,"events":{}}')
        else:
            raise


class _RunArgs:
    out = str(LOCAL_STORE_PATH)
    filters = None
    range_km = "150"
    max_records = DEFAULT_MAX_RECORDS
    points = None
    force_empty = False
    headless = False


def publish_to_github() -> None:
    if not GITHUB_TOKEN:
        print(
            "GITHUB_TOKEN not set - skipping publish. The scraped data only "
            "exists in this container's ephemeral filesystem.",
            file=sys.stderr,
        )
        return

    current = github_request(f"{API_URL}?ref=main", token=GITHUB_TOKEN)
    current_sha = current["sha"]

    encoded = base64.b64encode(LOCAL_STORE_PATH.read_bytes()).decode()
    github_request(
        API_URL,
        token=GITHUB_TOKEN,
        method="PUT",
        body={
            "message": f"Auto-sync Pokemon events data ({date.today().isoformat()}) [Apify]",
            "content": encoded,
            "sha": current_sha,
            "branch": "main",
        },
    )
    print("Published data/events.json to GitHub.")


def check_github_token() -> None:
    """Fail in seconds, not after a 20+ minute scrape, if the token is bad."""
    if not GITHUB_TOKEN:
        return
    try:
        github_request(f"{API_URL}?ref=main", token=GITHUB_TOKEN)
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403, 404):
            print(
                f"GitHub rejected GITHUB_TOKEN (HTTP {exc.code}). It is likely "
                "expired, revoked, or lacks Contents read/write on "
                f"{REPO}. Regenerate it, update the Apify secret, and rebuild "
                "the actor. Aborting before scraping.",
                file=sys.stderr,
            )
            sys.exit(1)
        raise


def main() -> None:
    check_github_token()
    download_current_store()
    try:
        cmd_run(_RunArgs())
    except SuspiciousEmptyFetchError as exc:
        print(f"Refusing to publish: {exc}", file=sys.stderr)
        sys.exit(1)
    publish_to_github()


if __name__ == "__main__":
    main()
