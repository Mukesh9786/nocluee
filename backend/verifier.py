"""Step 04: Deterministic plain-Python verification checks.

Verifies without LLM calls:
1. Extracted `exact_wording` exists substring/word-for-word in fetched page content.
2. HTTP link is live (`status_code == 200`).
3. `published_date` is valid and rows are sorted chronologically ascending.
Failed or hallucinated entries are dropped and recorded with explicit reasons.
"""

from __future__ import annotations

import asyncio
import re
from datetime import datetime
from typing import Optional
from urllib.parse import urlparse

import httpx

from models import DroppedEntry, LedgerCandidate, VerifiedLedgerRow

_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_WHITESPACE_RE = re.compile(r"\s+")
_PUNCT_MAP = str.maketrans(
    {
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2013": "-",
        "\u2014": "-",
        "\u00a0": " ",
    }
)


def normalize_text(text: str) -> str:
    """Normalize quotes, dashes, markdown links/emphasis, and whitespace."""
    if not text:
        return ""
    cleaned = text.translate(_PUNCT_MAP)
    cleaned = _MD_LINK_RE.sub(r"\1", cleaned)
    cleaned = cleaned.replace("**", "").replace("__", "").replace("`", "")
    cleaned = _WHITESPACE_RE.sub(" ", cleaned).strip().lower()
    return cleaned


def verify_quote_in_content(exact_wording: str, page_content: str) -> tuple[bool, str]:
    """Check whether `exact_wording` appears verbatim or whitespace-normalized in `page_content`."""
    quote = (exact_wording or "").strip()
    if len(quote) < 6 or not page_content:
        return False, "not_found"

    if quote in page_content:
        return True, "exact"

    norm_quote = normalize_text(quote)
    norm_content = normalize_text(page_content)
    if norm_quote and norm_quote in norm_content:
        return True, "normalized"

    return False, "not_found"


def parse_iso_date(raw_date: Optional[str]) -> Optional[str]:
    """Parse common date strings into strict YYYY-MM-DD, or return None if invalid."""
    if not raw_date or not isinstance(raw_date, str):
        return None
    val = raw_date.strip()
    if not val:
        return None

    # ISO timestamp or YYYY-MM-DD prefix
    iso_match = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})(?:[T\s].*)?$", val)
    if iso_match:
        try:
            dt = datetime(int(iso_match.group(1)), int(iso_match.group(2)), int(iso_match.group(3)))
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            return None

    # Slash format YYYY/MM/DD
    slash_match = re.match(r"^(\d{4})/(\d{1,2})/(\d{1,2})$", val)
    if slash_match:
        try:
            dt = datetime(int(slash_match.group(1)), int(slash_match.group(2)), int(slash_match.group(3)))
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            return None

    for fmt in (
        "%B %d, %Y",
        "%b %d, %Y",
        "%d %B %Y",
        "%d %b %Y",
        "%Y-%m",
    ):
        try:
            dt = datetime.strptime(val, fmt)
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            continue

    return None


async def check_url_live(
    url: str,
    client: httpx.AsyncClient,
) -> tuple[bool, Optional[int], Optional[str]]:
    """Verify HTTP endpoint returns status_code == 200."""
    parsed = urlparse(url or "")
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return False, None, "Invalid URL format"

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }

    try:
        resp = await client.head(url, headers=headers, follow_redirects=True)
        if resp.status_code == 200:
            return True, 200, None
        if resp.status_code in (400, 403, 405, 501):
            async with client.stream("GET", url, headers=headers, follow_redirects=True) as get_resp:
                return get_resp.status_code == 200, get_resp.status_code, (
                    None if get_resp.status_code == 200 else f"HTTP {get_resp.status_code}"
                )
        return False, resp.status_code, f"HTTP {resp.status_code}"
    except httpx.HTTPError as exc:
        return False, None, f"HTTP request failed: {type(exc).__name__}"


async def verify_and_sort_ledger(
    candidates: list[LedgerCandidate],
    *,
    verify_http: bool = True,
) -> tuple[list[VerifiedLedgerRow], list[DroppedEntry]]:
    """Run all deterministic Step 04 checks and return chronologically sorted verified rows."""
    # Deduplicate by normalized URL, preferring primary candidates or longer fetched content
    deduped: dict[str, LedgerCandidate] = {}
    for item in candidates:
        key = item.url.strip().rstrip("/").lower()
        if not key:
            continue
        existing = deduped.get(key)
        if existing is None:
            deduped[key] = item
        elif (item.is_primary_candidate and not existing.is_primary_candidate) or (
            len(item.fetched_content) > len(existing.fetched_content)
        ):
            deduped[key] = item

    unique_candidates = list(deduped.values())
    if not unique_candidates:
        return [], []

    http_results: list[tuple[bool, Optional[int], Optional[str]]]
    if verify_http:
        async with httpx.AsyncClient(timeout=8.0) as client:
            http_results = await asyncio.gather(
                *(check_url_live(c.url, client) for c in unique_candidates)
            )
    else:
        http_results = [(True, 200, None) for _ in unique_candidates]

    verified: list[VerifiedLedgerRow] = []
    dropped: list[DroppedEntry] = []

    for candidate, (is_live, status_code, http_err) in zip(unique_candidates, http_results):
        reasons: list[str] = []

        normalized_date = parse_iso_date(candidate.published_date)
        if not normalized_date:
            reasons.append(f"Invalid or missing published_date ({candidate.published_date!r})")

        quote_ok, match_type = verify_quote_in_content(
            candidate.exact_wording, candidate.fetched_content
        )
        if not quote_ok:
            reasons.append("Exact wording not found in fetched page content")

        if not is_live or status_code != 200:
            reasons.append(f"Link not live (expected HTTP 200, got {http_err or status_code})")

        if reasons:
            dropped.append(
                DroppedEntry(
                    publisher=candidate.publisher,
                    url=candidate.url,
                    published_date=candidate.published_date or "unknown",
                    reason="; ".join(reasons),
                )
            )
            continue

        verified.append(
            VerifiedLedgerRow(
                publisher=candidate.publisher,
                published_date=normalized_date,  # type: ignore[arg-type]
                exact_wording=candidate.exact_wording.strip(),
                url=candidate.url.strip(),
                title=candidate.title.strip(),
                is_primary_candidate=candidate.is_primary_candidate,
                http_status=status_code,
                quote_verified=True,
                match_type=match_type,
            )
        )

    # Sort chronologically ascending (earliest primary source first)
    verified.sort(key=lambda row: (row.published_date, 0 if row.is_primary_candidate else 1, row.publisher))
    return verified, dropped
