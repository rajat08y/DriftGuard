#!/usr/bin/env python3
"""FastAPI webhook server that detects AI-generated "slop" in GitHub PRs and Slack
messages via the five-factor semantic drift model defined in ``utils.py``."""

import datetime
import logging
import os
import re
from typing import Any, Optional

import httpx
from fastapi import FastAPI, Header, HTTPException, Request, Response, status
from pydantic import BaseModel
from rich.console import Console
from rich.table import Table

from utils import (
    calculate_slop_score,
    fetch_and_analyze_diff,
    load_history,
    save_history,
)

# ── Logging ─────────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("driftguard")

console = Console()

# ── FastAPI app ─────────────────────────────────────────────────────────────

app = FastAPI(
    title="DriftGuard",
    description="5-Factor semantic drift detection engine for GitHub PRs, Slack messages, and documentation.",
    version="1.0.0",
)

from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Models ──────────────────────────────────────────────────────────────────


class StatusResponse(BaseModel):
    status: str
    message: str
    data: Optional[dict[str, Any]] = None


# ── DRIFT / AUTHENTIC constants ─────────────────────────────────────────────

STATUS_DRIFT: str = "🚨 DRIFT DETECTED"
STATUS_AUTHENTIC: str = "✅ AUTHENTIC"


# ── Helpers ─────────────────────────────────────────────────────────────────


def _build_comment_body(
    pr_number: int,
    entropy: float,
    added_lines: int,
    structural_count: int,
    drift_status: str,
) -> str:
    """Format a GitHub-flavoured markdown comment table with analysis results."""
    return (
        f"### 🔍 Semantic Drift Analysis Results\n\n"
        f"| Metric | Value |\n"
        f"| --- | --- |\n"
        f"| **Entropy Score** | `{entropy:.4f}` |\n"
        f"| **Lines Added** | `{added_lines}` |\n"
        f"| **Structural Elements Found** | `{structural_count}` |\n"
        f"| **Drift Status** | **{drift_status}** |\n"
    )


def _make_history_entry(
    *,
    track: str,
    repo: Optional[str],
    pr_number: Optional[int],
    author: str,
    entropy: float,
    type_token_ratio: float,
    compression: float,
    word_entropy: float,
    filler_count: int,
    lines_added: int,
    structural_elements: int,
    drift_status: str,
) -> dict[str, Any]:
    """Create a serialisable history entry from raw metrics."""
    return {
        "track": track,
        "timestamp": datetime.datetime.now().isoformat(),
        "repo": repo,
        "pr_number": pr_number,
        "author": author,
        "entropy": round(entropy, 4),
        "type_token_ratio": round(type_token_ratio, 4),
        "compression": round(compression, 4),
        "word_entropy": round(word_entropy, 4),
        "filler_count": filler_count,
        "lines_added": lines_added,
        "structural_elements": structural_elements,
        "status": drift_status,
    }


def _append_to_history(entry: dict[str, Any]) -> None:
    """Load, append, and save a single history entry.  Aims to never crash."""
    history = load_history()
    history.append(entry)
    save_history(history)


async def _send_slack_alert(
    pr_number: int, repo: str, author: str, entropy: float
) -> None:
    """Send a drift alert to Slack when ``SLACK_WEBHOOK_URL`` is configured.

    Args:
        pr_number: GitHub PR number.
        repo: Full repository name (``owner/repo``).
        author: GitHub login of the PR author.
        entropy: Character entropy score from the analysis.
    """
    webhook_url: Optional[str] = os.getenv("SLACK_WEBHOOK_URL")
    if not webhook_url:
        console.print("[yellow]Slack Webhook not configured. Skipping alert.[/yellow]")
        return

    payload = {
        "text": (
            f"🚨 *Semantic Drift Alert* 🚨\n"
            f"User `{author}` submitted PR #{pr_number} in `{repo}` "
            f"with highly predictable AI-text (Entropy: {entropy:.2f}). "
            f"Human review required."
        )
    }
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(webhook_url, json=payload, timeout=10.0)
            resp.raise_for_status()
            logger.info("Successfully sent Slack alert for PR #%d", pr_number)
    except Exception:
        logger.exception("Failed to send Slack alert for PR #%d", pr_number)


async def _post_github_comment(
    repo_name: str, pr_number: int, comment_body: str
) -> None:
    """Post an analysis comment to the GitHub issue (PR) thread.

    Args:
        repo_name: ``owner/repo`` string.
        pr_number: Pull request number.
        comment_body: Markdown text for the comment.
    """
    github_token: Optional[str] = os.getenv("GITHUB_TOKEN")
    if not github_token:
        logger.warning("GITHUB_TOKEN is missing — comment not posted.")
        console.print(
            f"[yellow]GITHUB_TOKEN missing. Comment not posted.[/yellow]"
        )
        return

    url = f"https://api.github.com/repos/{repo_name}/issues/{pr_number}/comments"
    headers = {
        "Authorization": f"Bearer {github_token}",
        "Accept": "application/vnd.github.v3+json",
        "User-Agent": "DriftGuard",
    }
    async with httpx.AsyncClient() as client:
        resp = await client.post(url, json={"body": comment_body}, headers=headers)
        if resp.status_code == 201:
            logger.info("Successfully posted comment to PR #%d", pr_number)
        else:
            logger.error(
                "GitHub comment failed (%d): %s", resp.status_code, resp.text
            )


def _print_rich_table(
    pr_number: int,
    repo_name: str,
    entropy: float,
    type_token_ratio: float,
    added_lines: int,
    structural_count: int,
    drift_status: str,
) -> None:
    """Pretty-print the analysis summary to the terminal using Rich."""
    table = Table(title=f"Semantic Drift Analysis — PR #{pr_number} ({repo_name})")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="magenta")

    entropy_style = "red" if entropy < 4.0 else "green"
    table.add_row("Entropy Score", f"[{entropy_style}]{entropy:.4f}[/{entropy_style}]")
    table.add_row("Type-Token Ratio", f"{type_token_ratio:.4f}")
    table.add_row("Lines Added", str(added_lines))
    table.add_row("Structural Elements", str(structural_count))

    verdict_style = (
        "bold red" if drift_status == STATUS_DRIFT else "bold green"
    )
    safe_status = drift_status.replace("🚨 ", "").replace("✅ ", "")
    table.add_row("Final Verdict", f"[{verdict_style}]{safe_status}[/{verdict_style}]")

    console.print(table)


def parse_github_url(url: str) -> dict[str, Any]:
    """Parse a GitHub URL and return its type and components.

    Args:
        url: A GitHub URL, e.g. ``https://github.com/owner/repo``
            or ``https://github.com/owner/repo/pull/123``.

    Returns:
        ``{"type": "repo", "owner": str, "repo": str}`` for repository URLs,
        or ``{"type": "pr", "owner": str, "repo": str, "pull_number": int}``
        for pull request URLs.

    Raises:
        ValueError: If the URL does not match either pattern.
    """
    url = url.rstrip("/").rstrip()

    pr_match = re.search(r"github\.com/([^/]+)/([^/]+)/pull/(\d+)", url)
    if pr_match:
        return {
            "type": "pr",
            "owner": pr_match.group(1),
            "repo": pr_match.group(2),
            "pull_number": int(pr_match.group(3)),
        }

    repo_match = re.search(r"github\.com/([^/]+)/([^/]+)/?$", url)
    if repo_match:
        return {
            "type": "repo",
            "owner": repo_match.group(1),
            "repo": repo_match.group(2),
        }

    raise ValueError(
        "Invalid GitHub URL. Expected: https://github.com/owner/repo "
        "or https://github.com/owner/repo/pull/123"
    )


# ── Endpoints ───────────────────────────────────────────────────────────────


@app.get("/", response_model=StatusResponse)
async def health_check() -> StatusResponse:
    """Liveness check — always returns HTTP 200."""
    return StatusResponse(status="OK", message="DriftGuard is healthy and running.")


@app.get("/mock-diff/{scenario}")
async def mock_diff(scenario: str) -> Response:
    """Return a synthetic git diff for the given scenario.

    Args:
        scenario: ``"human"``, ``"slop"``, or ``"refactor"``.
    """
    if scenario == "human":
        header = [
            "diff --git a/test.py b/test.py",
            "--- a/test.py",
            "+++ b/test.py",
            "@@ -1,1 +1,100 @@",
        ]
        diff = "\n".join(
            header + [f"+def new_human_func_{i}():" for i in range(1, 101)]
        )
    elif scenario == "slop":
        header = [
            "diff --git a/slop.py b/slop.py",
            "--- a/slop.py",
            "+++ b/slop.py",
            "@@ -1,1 +1,100 @@",
        ]
        diff = "\n".join(
            header + [f"+def slop_func_{i}():" for i in range(1, 101)]
        )
    else:
        diff = (
            "diff --git a/refactor.py b/refactor.py\n"
            "--- a/refactor.py\n"
            "+++ b/refactor.py\n"
            "@@ -1,5 +1,5 @@\n"
            "-def old_func():\n"
            "-    pass\n"
        )
    return Response(content=diff, media_type="text/plain")


@app.post("/webhook")
async def handle_webhook(
    request: Request,
    x_github_event: Optional[str] = Header(None, alias="X-GitHub-Event"),
) -> dict[str, Any]:
    """Process a GitHub pull_request webhook.

    On ``opened`` / ``synchronize``: fetches the diff, runs all five slop
    indicators, logs results to history, optionally posts a comment to GitHub
    and fires a Slack alert.
    """
    if x_github_event != "pull_request":
        logger.warning("Unsupported event header: %s", x_github_event)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported event",
        )

    try:
        payload: dict[str, Any] = await request.json()
    except Exception:
        logger.exception("Failed to parse JSON body")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid JSON payload.",
        )

    action: str = payload.get("action", "")
    pull_request: dict[str, Any] = payload.get("pull_request") or {}
    repository: dict[str, Any] = payload.get("repository") or {}

    pr_number: Optional[int] = pull_request.get("number")
    pr_body: Optional[str] = pull_request.get("body")
    pr_diff_url: Optional[str] = pull_request.get("diff_url")
    repo_name: str = repository.get("full_name", "")
    author: str = (pull_request.get("user") or {}).get("login", "unknown_dev")

    console.print(
        f"[WEBHOOK] Received PR #{pr_number} for {repo_name} — Action: {action}"
    )

    if action not in ("opened", "synchronize") or not pr_diff_url:
        return {"status": "accepted", "pr": pr_number}

    try:
        metrics = calculate_slop_score(pr_body or "")
        entropy: float = metrics["char_entropy"]
        type_token_ratio: float = metrics["type_token_ratio"]

        diff_data = await fetch_and_analyze_diff(pr_diff_url)
        added_lines: int = diff_data["total_added_lines"]
        structural_count: int = diff_data["structural_signatures"]

        drift_status = STATUS_DRIFT if metrics["is_slop"] else STATUS_AUTHENTIC

        entry = _make_history_entry(
            track="code_review",
            repo=repo_name,
            pr_number=pr_number,
            author=author,
            entropy=entropy,
            type_token_ratio=type_token_ratio,
            compression=metrics["compression"],
            word_entropy=metrics["word_entropy"],
            filler_count=metrics["filler_count"],
            lines_added=added_lines,
            structural_elements=structural_count,
            drift_status=drift_status,
        )
        _append_to_history(entry)

        if drift_status == STATUS_DRIFT:
            await _send_slack_alert(pr_number, repo_name, author, entropy)

        _print_rich_table(
            pr_number=pr_number,
            repo_name=repo_name,
            entropy=entropy,
            type_token_ratio=type_token_ratio,
            added_lines=added_lines,
            structural_count=structural_count,
            drift_status=drift_status,
        )

        comment_body = _build_comment_body(
            pr_number, entropy, added_lines, structural_count, drift_status
        )

        safe_status = drift_status.replace("🚨 ", "").replace("✅ ", "")
        console.print(
            f"[ANALYSIS SUMMARY] PR #{pr_number} — Entropy: {entropy:.4f}, Added Lines: {added_lines}, "
            f"Structural Markers: {structural_count}, Status: {safe_status}"
        )

        await _post_github_comment(repo_name, pr_number, comment_body)

    except Exception:
        logger.exception("Failed during analysis / postback for PR #%s", pr_number)

    return {"status": "accepted", "pr": pr_number}


@app.post("/slack-webhook")
async def handle_slack_webhook(request: Request) -> dict[str, Any]:
    """Ingest a simulated Slack message payload and score it for AI slop.

    Request body: ``{"type": "message", "text": "...", "user": "U12345"}``
    """
    try:
        payload: dict[str, Any] = await request.json()
    except Exception:
        logger.exception("Failed to parse Slack JSON payload")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid JSON payload.",
        )

    text: str = payload.get("text", "")
    user: str = payload.get("user", "unknown_user")

    metrics = calculate_slop_score(text)
    entropy: float = metrics["char_entropy"]
    type_token_ratio: float = metrics["type_token_ratio"]
    is_bloated: bool = metrics["is_slop"]

    drift_status = STATUS_DRIFT if is_bloated else STATUS_AUTHENTIC

    entry = _make_history_entry(
        track="comms",
        repo=None,
        pr_number=None,
        author=user,
        entropy=entropy,
        type_token_ratio=type_token_ratio,
        compression=metrics["compression"],
        word_entropy=metrics["word_entropy"],
        filler_count=metrics["filler_count"],
        lines_added=0,
        structural_elements=0,
        drift_status=drift_status,
    )
    _append_to_history(entry)

    safe_status = drift_status.replace("🚨 ", "").replace("✅ ", "")
    console.print(
        f"[SLACK WEBHOOK] Ingested message from {user} — "
        f"Word Count: {len(text.split())}, TTR: {type_token_ratio:.4f} -> Result: {safe_status}"
    )

    return {
        "entropy": round(entropy, 4),
        "type_token_ratio": round(type_token_ratio, 4),
        "compression": round(metrics["compression"], 4),
        "word_entropy": round(metrics["word_entropy"], 4),
        "filler_count": metrics["filler_count"],
        "flagged": is_bloated,
        "status": drift_status,
    }


@app.get("/scan-url")
async def scan_pr_url(pr_url: str):
    match = re.search(r"github\.com/([^/]+)/([^/]+)/pull/(\d+)", pr_url)
    if not match:
        raise HTTPException(
            status_code=400,
            detail="Invalid GitHub PR URL. Format must be: https://github.com/owner/repo/pull/number"
        )
    owner, repo, pull_number = match.groups()

    api_url = f"https://api.github.com/repos/{owner}/{repo}/pulls/{pull_number}"
    headers = {"User-Agent": "DriftGuard", "Accept": "application/vnd.github.v3+json"}
    github_token = os.getenv("GITHUB_TOKEN")
    if github_token:
        headers["Authorization"] = f"Bearer {github_token}"

    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(api_url, headers=headers, timeout=10.0)
            if response.status_code != 200:
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"GitHub API returned error: {response.text}"
                )
            pr_data = response.json()
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=500,
            detail=f"HTTP request to GitHub API failed: {exc}"
        )

    pr_body = pr_data.get("body") or ""
    metrics = calculate_slop_score(pr_body)
    return metrics


@app.get("/fetch-repo-prs")
async def fetch_repo_prs(repo_url: str) -> list[dict[str, Any]]:
    """Fetch the 10 most-recent open PRs from a GitHub repository.

    Args:
        repo_url: Full repository URL, e.g. ``https://github.com/owner/repo``.
    """
    match = re.search(r"github\.com/([^/]+)/([^/]+)/?$", repo_url.rstrip("/"))
    if not match:
        raise HTTPException(
            status_code=400,
            detail="Invalid GitHub repository URL. Format: https://github.com/owner/repo",
        )
    owner, repo = match.groups()

    api_url = f"https://api.github.com/repos/{owner}/{repo}/pulls"
    headers = {"User-Agent": "DriftGuard", "Accept": "application/vnd.github.v3+json"}
    github_token = os.getenv("GITHUB_TOKEN")
    if github_token:
        headers["Authorization"] = f"Bearer {github_token}"

    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                api_url,
                headers=headers,
                params={"state": "open", "per_page": 10},
                timeout=10.0,
            )
            if resp.status_code == 404:
                raise HTTPException(
                    status_code=404,
                    detail=f"Repository '{owner}/{repo}' not found on GitHub.",
                )
            if resp.status_code != 200:
                raise HTTPException(
                    status_code=resp.status_code,
                    detail=f"GitHub API error: {resp.text}",
                )
            prs = resp.json()
    except httpx.RequestError as exc:
        raise HTTPException(status_code=500, detail=f"Network error: {exc}")

    return [
        {
            "number": pr["number"],
            "title": pr["title"],
            "author": (pr.get("user") or {}).get("login", "unknown"),
            "body": pr.get("body") or "",
        }
        for pr in prs
    ]


class AnalyzeTextRequest(BaseModel):
    text: str


class GitHubUrlRequest(BaseModel):
    url: str


@app.post("/analyze-text")
async def analyze_text(payload: AnalyzeTextRequest) -> dict[str, Any]:
    """Run the 5-factor slop engine on arbitrary text.

    Args:
        payload: JSON body with a ``text`` field.
    """
    return calculate_slop_score(payload.text)


@app.post("/fetch-github-data")
async def fetch_github_data(payload: GitHubUrlRequest) -> dict[str, Any]:
    """Smart URL auditor — accept a GitHub URL and return PRs or direct analysis.

    - **REPO URL** → returns ``{"type": "repo_list", "prs": [...]}`` with the 15
      most recent open PRs.
    - **PR URL** → instantly runs the 5-factor slop engine and returns
      ``{"type": "direct_analysis", ...metrics}``.

    Args:
        payload: JSON body with a ``url`` field.
    """
    try:
        parsed = parse_github_url(payload.url)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    headers: dict[str, str] = {
        "User-Agent": "DriftGuard",
        "Accept": "application/vnd.github.v3+json",
    }
    token = os.getenv("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    if parsed["type"] == "repo":
        api_url = (
            f"https://api.github.com/repos/{parsed['owner']}/{parsed['repo']}/pulls"
        )
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.get(
                    api_url,
                    headers=headers,
                    params={"state": "open", "per_page": 15},
                    timeout=10.0,
                )
                if resp.status_code == 404:
                    raise HTTPException(
                        status_code=404,
                        detail=f"Repository '{parsed['owner']}/{parsed['repo']}' "
                        "not found or is private.",
                    )
                if resp.status_code != 200:
                    raise HTTPException(
                        status_code=resp.status_code,
                        detail=f"GitHub API error: {resp.text}",
                    )
                prs = resp.json()
        except httpx.RequestError as exc:
            raise HTTPException(
                status_code=500, detail=f"Network error: {exc}"
            )

        return {
            "type": "repo_list",
            "prs": [
                {
                    "number": pr["number"],
                    "title": pr["title"],
                    "author": (pr.get("user") or {}).get("login", "unknown"),
                    "body": pr.get("body") or "",
                }
                for pr in prs
            ],
        }

    # PR type — direct analysis
    api_url = (
        f"https://api.github.com/repos/{parsed['owner']}/{parsed['repo']}"
        f"/pulls/{parsed['pull_number']}"
    )
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(api_url, headers=headers, timeout=10.0)
            if resp.status_code == 404:
                raise HTTPException(
                    status_code=404,
                    detail=f"PR #{parsed['pull_number']} not found in "
                    f"'{parsed['owner']}/{parsed['repo']}' or repository is private.",
                )
            if resp.status_code != 200:
                raise HTTPException(
                    status_code=resp.status_code,
                    detail=f"GitHub API error: {resp.text}",
                )
            pr_data: dict[str, Any] = resp.json()
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=500, detail=f"Network error: {exc}"
        )

    body: str = pr_data.get("body") or ""
    metrics = calculate_slop_score(body)

    return {
        "type": "direct_analysis",
        "pr_number": pr_data["number"],
        "title": pr_data["title"],
        "author": (pr_data.get("user") or {}).get("login", "unknown"),
        "body": body,
        **metrics,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
