"""Math utilities for semantic drift detection — Shannon entropy, compression ratio,
lexical diversity (TTR), and AI-filler phrase scoring."""

import json
import logging
import math
import os
import zlib
from collections import Counter
from typing import Any

import httpx
from rich.console import Console

logger = logging.getLogger("driftguard")
console = Console()

BASE_DIR: str = os.path.dirname(os.path.abspath(__file__))
HISTORY_FILE: str = os.path.join(BASE_DIR, "pr_history.json")

AI_FILLER_PHRASES: list[str] = [
    "delve",
    "testament to",
    "leverage synergies",
    "in today's fast-paced",
    "paradigm shift",
    "moreover",
    "consequently",
    "furthermore",
    "in addition",
    "as a result",
    "going forward",
    "holistic approach",
    "important to note",
    "core competencies",
    "comprehensive solution",
    "streamline",
    "maximize productivity",
    "optimize",
    "cutting-edge",
    "game-changer",
    "robust and scalable",
    "enterprise-grade",
    "industry best practices",
    "align our",
    "stakeholders",
    "drive significant value",
    "strategic objectives",
    "cross-functional",
    "actionable insights",
    "circle back",
    "move the needle",
    "low-hanging fruit",
    "deep dive",
    "it is crucial that",
    "excited to announce",
]


def _entropy(counts: list[int], total: int) -> float:
    """Calculate Shannon entropy from a sequence of frequency counts.

    Args:
        counts: Frequency values for each symbol.
        total: Sum of all counts.

    Returns:
        Shannon entropy in bits (>= 0).
    """
    if total == 0:
        return 0.0
    return -sum((c / total) * math.log2(c / total) for c in counts)


def calculate_shannon_entropy(text: str) -> float:
    """Character-level Shannon entropy.

    Args:
        text: Input string.

    Returns:
        Entropy score (bits per character), or 0.0 if text is empty.
    """
    if not text:
        return 0.0
    return _entropy(list(Counter(text).values()), len(text))


def calculate_word_entropy(text: str) -> float:
    """Word-level Shannon entropy after lowercasing.

    Args:
        text: Input string.

    Returns:
        Entropy score (bits per word), or 0.0 if text has no words.
    """
    words = text.lower().split()
    if not words:
        return 0.0
    return _entropy(list(Counter(words).values()), len(words))


def calculate_type_token_ratio(text: str) -> float:
    """Lexical diversity as Type-Token Ratio (unique / total words).

    Args:
        text: Input string.

    Returns:
        Ratio in [0, 1]; 0.0 when text is empty.
    """
    words = text.lower().split()
    if not words:
        return 0.0
    return len(set(words)) / len(words)


def calculate_compression_ratio(text: str) -> float:
    """zlib compression ratio — higher values indicate more redundancy.

    Args:
        text: Input string.

    Returns:
        ``len(original_bytes) / len(compressed_bytes)``, or 0.0 for empty text.
    """
    if not text:
        return 0.0
    original = text.encode("utf-8")
    if not original:
        return 0.0
    compressed = zlib.compress(original)
    return len(original) / len(compressed)


def count_ai_filler_phrases(text: str) -> int:
    """Count occurrences of known AI-only cliché phrases in **text**.

    Args:
        text: Input string (case-insensitive matching).

    Returns:
        Total number of filler phrase occurrences found.
    """
    lower = text.lower()
    return sum(lower.count(phrase) for phrase in AI_FILLER_PHRASES)


def calculate_slop_score(text: str) -> dict[str, Any]:
    """Run all five drift-indicator metrics and decide the slop verdict.

    The algorithm adds one point for each condition met:
      - Compression ratio > 2.4
      - Type-Token Ratio < 0.40 (low lexical diversity)
      - Character entropy < 3.8
      - Word entropy < 4.0
      - >= 2 AI filler phrase occurrences detected

    A score of **3+ points** signals "slop". Phrase-heavy text is also flagged,
    because polished AI boilerplate can have high entropy while still being
    dominated by generic filler.

    Args:
        text: Raw PR body or Slack message text.

    Returns:
        Dict with every raw metric plus the boolean ``is_slop``.
    """
    compression = calculate_compression_ratio(text)
    ttr = calculate_type_token_ratio(text)
    char_entropy = calculate_shannon_entropy(text)
    word_entropy = calculate_word_entropy(text)
    filler_count = count_ai_filler_phrases(text)

    points = sum([
        compression > 2.4,
        ttr < 0.40,
        char_entropy < 3.8,
        word_entropy < 4.0,
        filler_count >= 2,
    ])

    is_slop = (
        points >= 3
        or filler_count >= 3
        or (filler_count >= 1 and compression > 1.7 and ttr < 0.75)
    )

    return {
        "compression": compression,
        "type_token_ratio": ttr,
        "char_entropy": char_entropy,
        "word_entropy": word_entropy,
        "filler_count": filler_count,
        "is_slop": is_slop,
    }


async def fetch_and_analyze_diff(diff_url: str) -> dict[str, int]:
    """Fetch a GitHub unified diff and count added lines + code-structured lines.

    Args:
        diff_url: Full URL to the GitHub diff endpoint.

    Returns:
        ``{"total_added_lines": int, "structural_signatures": int}``.
        Zeros are returned on any fetch / parse failure.
    """
    headers = {"Accept": "application/vnd.github.v3.diff"}
    logger.info("Fetching diff from: %s", diff_url)

    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(diff_url, headers=headers, timeout=15.0)
            response.raise_for_status()
            diff_text: str = response.text
    except Exception:
        logger.exception("Error fetching diff from %s", diff_url)
        return {"total_added_lines": 0, "structural_signatures": 0}

    added = 0
    structural = 0

    for line in diff_text.splitlines():
        if line.startswith("+") and not line.startswith("+++"):
            added += 1
            if any(kw in line for kw in ("def ", "class ", "async def ")):
                structural += 1

    result: dict[str, int] = {
        "total_added_lines": added,
        "structural_signatures": structural,
    }

    console.print(
        f"[DIFF ANALYSIS] Metrics for {diff_url} — Total Added Lines: {added}, Structural Signatures: {structural}"
    )
    logger.info("Diff analysis complete: %s", result)

    return result


# ── History-file helpers (consumed by main.py) ──────────────────────────────


def load_history() -> list[dict[str, Any]]:
    """Load existing history records from the JSON file.

    Returns:
        List of entry dicts (empty on file-not-found or parse error).
    """
    if not os.path.exists(HISTORY_FILE):
        return []
    try:
        with open(HISTORY_FILE, "r") as f:
            return json.load(f)
    except Exception:
        logger.exception("Error reading %s, resetting history", HISTORY_FILE)
        return []


def save_history(entries: list[dict[str, Any]]) -> None:
    """Write the full history list back to disk.

    Args:
        entries: Complete list of history dicts to persist.
    """
    try:
        with open(HISTORY_FILE, "w") as f:
            json.dump(entries, f, indent=2)
    except Exception:
        logger.exception("Failed to write %s", HISTORY_FILE)
