"""6-step Reality Check Engine pipeline using Google ADK, TinyFish, and Langfuse."""

from __future__ import annotations

import asyncio
import json
import os
import re
import time
from typing import Any, Awaitable, Callable, Optional

from google.adk import Agent
from google.adk.runners import InMemoryRunner
from google.genai import types
from langfuse import get_client, observe
from tinyfish import AsyncTinyFish

from models import (
    ChatMessage,
    ChatResponse,
    CheckResponse,
    DroppedEntry,
    LedgerCandidate,
    PipelineStepId,
    PrimarySourceSummary,
    SampleClaim,
    TimelineNode,
    VerdictType,
    VerificationSummary,
)
from verifier import parse_iso_date, verify_and_sort_ledger

VALID_VERDICTS: set[str] = {
    "MATCHES",
    "ROUNDED",
    "CHANGED",
    "MISQUOTED",
    "NO SOURCE FOUND",
}

SAMPLE_CLAIMS: list[SampleClaim] = [
    SampleClaim(
        id="remote-productivity",
        label="Remote Work Productivity",
        tag="ROUNDED",
        claim="A Harvard study proved that 90% of remote workers are less productive and burnout doubled in 2024.",
    ),
    SampleClaim(
        id="ai-jobs-quote",
        label="AI Engineering Jobs Quote",
        tag="MISQUOTED",
        claim="OpenAI's CEO admitted AI will eliminate 80% of all software engineering jobs within 2 years.",
    ),
]

StepCallback = Optional[Callable[[PipelineStepId, str, str], Awaitable[None]]]


def _extract_json_payload(raw_text: str) -> dict[str, Any]:
    """Parse JSON from an LLM response, stripping optional markdown code fences."""
    cleaned = (raw_text or "").strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    else:
        first_brace = cleaned.find("{")
        last_brace = cleaned.rfind("}")
        if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
            cleaned = cleaned[first_brace : last_brace + 1]
    return json.loads(cleaned)


def _safe_langfuse_trace_url() -> Optional[str]:
    """Return the active Langfuse trace URL when Langfuse credentials are configured."""
    if not (os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY")):
        return None
    try:
        client = get_client()
        return client.get_trace_url()
    except Exception:
        return None


def _safe_langfuse_flush() -> None:
    if not (os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY")):
        return
    try:
        get_client().flush()
    except Exception:
        pass


@observe(name="reality_check_chat", as_type="generation")
async def chat_with_reality_check_assistant(
    message: str,
    history: list[ChatMessage],
    claim_context: Optional[str] = None,
) -> ChatResponse:
    """Answer questions about a claim and the Reality Check Engine's findings."""
    if not os.getenv("GEMINI_API_KEY", "").strip():
        raise RuntimeError("GEMINI_API_KEY is not configured")

    transcript = "\n".join(
        f"{chat.role.upper()}: {chat.content}" for chat in history[-20:]
    )
    prompt = (
        "Conversation history:\n"
        f"{transcript or '(none)'}\n\n"
        "Latest user message:\n"
        f"{message}\n"
    )
    if claim_context:
        prompt += f"\nReality Check result context:\n{claim_context[:4000]}\n"

    agent = Agent(
        name="reality_check_assistant",
        model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        instruction=(
            "You are a factual, concise assistant for the Reality Check Engine. "
            "Explain claims, provenance, evidence, uncertainty, and verdict terminology. "
            "Use the provided Reality Check result context when relevant. "
            "Do not invent sources, quotes, dates, or conclusions that are not in the context. "
            "Clearly distinguish verified evidence from inference and ask a clarifying question "
            "when the user's request is ambiguous."
        ),
    )
    runner = InMemoryRunner(agent=agent, app_name="reality_check_engine_chat")
    session = await runner.session_service.create_session(
        app_name=runner.app_name,
        user_id="reality_check_chat_user",
    )
    user_message = types.Content(
        role="user",
        parts=[types.Part.from_text(text=prompt)],
    )

    chunks: list[str] = []
    async for event in runner.run_async(
        user_id="reality_check_chat_user",
        session_id=session.id,
        new_message=user_message,
    ):
        if event.content and event.content.parts:
            for part in event.content.parts:
                if getattr(part, "text", None):
                    chunks.append(part.text)

    answer = "\n".join(chunks).strip()
    if not answer:
        raise RuntimeError("The chatbot returned an empty response")

    _safe_langfuse_flush()
    return ChatResponse(message=answer)


@observe(name="google_adk_agent_call", as_type="generation")
async def _run_adk_json_agent(
    *,
    agent_name: str,
    instruction: str,
    prompt: str,
    model: Optional[str] = None,
) -> dict[str, Any]:
    """Execute a single-turn Google ADK Agent with InMemoryRunner and parse JSON output."""
    resolved_model = model or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    agent = Agent(
        name=agent_name,
        model=resolved_model,
        instruction=instruction,
    )
    runner = InMemoryRunner(agent=agent, app_name="reality_check_engine")
    session = await runner.session_service.create_session(
        app_name=runner.app_name,
        user_id="reality_check_user",
    )
    user_message = types.Content(
        role="user",
        parts=[types.Part.from_text(text=prompt)],
    )

    chunks: list[str] = []
    async for event in runner.run_async(
        user_id="reality_check_user",
        session_id=session.id,
        new_message=user_message,
    ):
        if event.content and event.content.parts:
            for part in event.content.parts:
                if getattr(part, "text", None):
                    chunks.append(part.text)

    combined = "\n".join(chunks).strip()
    if not combined:
        raise ValueError(f"ADK agent {agent_name} returned empty output")
    return _extract_json_payload(combined)


def _domain_publisher(url: str, fallback: str = "") -> str:
    if fallback and fallback.strip():
        return fallback.strip()
    host = re.sub(r"^https?://", "", url).split("/")[0]
    host = re.sub(r"^www\.", "", host)
    return host or "Unknown Publisher"


def _trim_at_sentence_or_word(text: str, max_chars: int = 380) -> str:
    """Trim text cleanly at a sentence boundary (or word boundary) without cutting mid-word."""
    clean = re.sub(r"\s+", " ", (text or "")).strip()
    if len(clean) <= max_chars:
        return clean
    window = clean[:max_chars]
    # Prefer ending at the last sentence terminator if it keeps enough context
    last_punct = max(window.rfind(". "), window.rfind("! "), window.rfind("? "))
    if last_punct >= 80:
        return window[: last_punct + 1].strip()
    # Otherwise trim cleanly at the last space so no word is cut in half
    last_space = window.rfind(" ")
    if last_space >= 40:
        return window[:last_space].rstrip(",;:-")
    return window


def _find_best_excerpt(text: str, keywords: list[str]) -> str:
    """Deterministic fallback excerpt selector from fetched markdown text."""
    lines = [
        re.sub(r"\s+", " ", ln).strip()
        for ln in (text or "").splitlines()
        if len(ln.strip()) >= 30 and not ln.strip().startswith("#")
    ]
    if not lines:
        return _trim_at_sentence_or_word(text or "", 360)

    kw_lower = [k.lower() for k in keywords if len(k) > 2]
    scored = []
    for ln in lines[:120]:
        low = ln.lower()
        score = sum(1 for k in kw_lower if k in low)
        scored.append((score, ln))
    scored.sort(key=lambda item: item[0], reverse=True)
    return _trim_at_sentence_or_word(scored[0][1], 380)


@observe(name="01_split_claim")
async def step_01_split(claim: str) -> dict[str, Any]:
    """01 Split: Google ADK Gemini agent splits claim into atomic checkable statements."""
    instruction = (
        "You are Step 01 (Claim Splitter) of the Reality Check Engine. "
        "Split the user's input claim into atomic, independently checkable factual statements "
        "and generate concise web search queries to trace where it originated and how it spread. "
        "Respond strictly with valid JSON matching:\n"
        '{"atomic_claims": ["..."], "search_queries": ["...", "..."], "keywords": ["..."]}'
    )
    return await _run_adk_json_agent(
        agent_name="claim_splitter_agent",
        instruction=instruction,
        prompt=f"Input claim:\n{claim}",
    )


@observe(name="02_tinyfish_ledger", as_type="tool")
async def step_02_ledger(
    tf_client: AsyncTinyFish,
    claim: str,
    search_queries: list[str],
    keywords: list[str],
) -> list[LedgerCandidate]:
    """02 Ledger: TinyFish Search + Fetch builds chronological repeat ledger candidates."""
    queries = search_queries[:2] or [claim]
    search_responses = await asyncio.gather(
        *(tf_client.search.query(query=q) for q in queries),
        return_exceptions=True,
    )

    seen_urls: dict[str, dict[str, Any]] = {}
    for resp in search_responses:
        if isinstance(resp, Exception):
            continue
        for item in getattr(resp, "results", [])[:5]:
            url = (item.url or "").strip()
            if not url or url in seen_urls:
                continue
            seen_urls[url] = {
                "url": url,
                "title": item.title or "",
                "publisher": item.publisher or item.site_name or _domain_publisher(url),
                "date": item.date or "",
                "snippet": item.snippet or "",
            }

    target_urls = list(seen_urls.keys())[:6]
    if not target_urls:
        return []

    fetch_resp = await tf_client.fetch.get_contents(
        urls=target_urls,
        format="markdown",
        links=True,
        per_url_timeout_ms=8000,
    )

    candidates: list[LedgerCandidate] = []
    for page in getattr(fetch_resp, "results", []):
        meta = seen_urls.get(page.url) or seen_urls.get(page.final_url or "") or {}
        page_text = page.text or ""
        if not page_text.strip():
            continue

        pub_date = parse_iso_date(page.published_date) or parse_iso_date(meta.get("date")) or ""
        publisher = _domain_publisher(page.final_url or page.url, meta.get("publisher", ""))

        # Use Gemini ADK to pick a verbatim quote & missing date directly from page_text
        try:
            extracted = await _run_adk_json_agent(
                agent_name="ledger_quote_extractor",
                instruction=(
                    "Extract a VERBATIM 1-to-2 sentence quote from the provided page text that repeats, "
                    "reports on, or originates the claim. The quote MUST appear word-for-word inside page_text "
                    "with zero paraphrasing or ellipses. Also extract published_date in YYYY-MM-DD if visible. "
                    'Return JSON: {"exact_wording": "...", "published_date": "YYYY-MM-DD or empty"}'
                ),
                prompt=(
                    f"Claim: {claim}\n"
                    f"Known metadata date: {pub_date or 'unknown'}\n"
                    f"Page title: {page.title or meta.get('title', '')}\n"
                    f"Page text (excerpt):\n{page_text[:7000]}"
                ),
            )
            exact_wording = (extracted.get("exact_wording") or "").strip()
            if not pub_date:
                pub_date = parse_iso_date(extracted.get("published_date")) or ""
        except Exception:
            exact_wording = ""

        if not exact_wording:
            exact_wording = _find_best_excerpt(page_text, keywords)

        candidates.append(
            LedgerCandidate(
                publisher=publisher,
                published_date=pub_date,
                exact_wording=exact_wording,
                url=page.final_url or page.url,
                title=page.title or meta.get("title", ""),
                fetched_content=page_text,
                is_primary_candidate=False,
            )
        )

    return candidates


@observe(name="03_tinyfish_trace", as_type="tool")
async def step_03_trace(
    tf_client: AsyncTinyFish,
    claim: str,
    existing_candidates: list[LedgerCandidate],
    keywords: list[str],
) -> tuple[list[LedgerCandidate], str]:
    """03 Trace: TinyFish Research follows citations backward to find earliest primary source."""
    research_query = (
        f"Find the earliest original primary source (academic paper, official transcript, "
        f"or government/institutional report) with exact publication dates and URLs for: {claim}"
    )

    cited_brief = ""
    discovered_urls: list[tuple[str, str, str]] = []  # (url, title, date)
    run_id: Optional[str] = None
    research_run = None

    try:
        async def _stream_deep_research() -> Any:
            nonlocal run_id
            async with tf_client.research.stream(query=research_query, mode="deep") as stream:
                async for event in stream:
                    ev_run_id = getattr(event, "research_run_id", None)
                    if ev_run_id and not run_id:
                        run_id = ev_run_id
            if run_id:
                return await tf_client.research.get(run_id)
            return None

        research_run = await asyncio.wait_for(_stream_deep_research(), timeout=35.0)
    except asyncio.TimeoutError:
        if run_id:
            try:
                research_run = await tf_client.research.get(run_id)
            except Exception:
                research_run = None
    except Exception:
        research_run = None

    if research_run is not None:
        deep_res = getattr(research_run, "deep_result", None)
        quick_res = getattr(research_run, "quick_result", None)
        if deep_res and getattr(deep_res, "result", None):
            cited_brief = deep_res.result
        elif quick_res and getattr(quick_res, "answer", None):
            cited_brief = quick_res.answer
        elif getattr(research_run, "quick_result_summary", None):
            cited_brief = research_run.quick_result_summary or ""

        existing_url_set = {c.url.rstrip("/").lower() for c in existing_candidates}
        for ev in getattr(research_run, "evidence", None) or []:
            u = (ev.url or "").strip()
            if not u:
                continue
            if u.rstrip("/").lower() in existing_url_set:
                for cand in existing_candidates:
                    if cand.url.rstrip("/").lower() == u.rstrip("/").lower():
                        cand.is_primary_candidate = True
                        if not cand.published_date and ev.published_date:
                            cand.published_date = parse_iso_date(ev.published_date) or ""
            else:
                discovered_urls.append((u, ev.title or "", ev.published_date or ""))

    if not cited_brief and existing_candidates:
        try:
            brief_out = await _run_adk_json_agent(
                agent_name="citation_brief_agent",
                instruction=(
                    "Summarize in 2-3 crisp sentences which source among the fetched pages appears to be the "
                    "earliest primary origin and how downstream articles reference it. "
                    'Return JSON: {"cited_brief": "..."}'
                ),
                prompt=json.dumps(
                    [
                        {
                            "publisher": c.publisher,
                            "published_date": c.published_date,
                            "url": c.url,
                            "excerpt": c.exact_wording,
                        }
                        for c in existing_candidates
                    ],
                    indent=2,
                ),
            )
            cited_brief = (brief_out.get("cited_brief") or "").strip()
        except Exception:
            cited_brief = ""

    if discovered_urls:
        try:
            fetch_resp = await tf_client.fetch.get_contents(
                urls=[u for u, _, _ in discovered_urls[:3]],
                format="markdown",
                per_url_timeout_ms=8000,
            )
            meta_map = {u: (t, d) for u, t, d in discovered_urls}
            for page in getattr(fetch_resp, "results", []):
                page_text = page.text or ""
                if not page_text.strip():
                    continue
                t, d = meta_map.get(page.url, ("", ""))
                pub_date = parse_iso_date(page.published_date) or parse_iso_date(d) or ""
                try:
                    extracted = await _run_adk_json_agent(
                        agent_name="primary_quote_extractor",
                        instruction=(
                            "Extract a VERBATIM 1-to-2 sentence quote from page_text that states the original "
                            "finding or quote related to the claim. Must be word-for-word from page_text. "
                            'Return JSON: {"exact_wording": "...", "published_date": "YYYY-MM-DD or empty"}'
                        ),
                        prompt=f"Claim: {claim}\nKnown date: {pub_date or 'unknown'}\nPage text:\n{page_text[:7000]}",
                    )
                    exact_wording = (extracted.get("exact_wording") or "").strip()
                    if not pub_date:
                        pub_date = parse_iso_date(extracted.get("published_date")) or ""
                except Exception:
                    exact_wording = ""

                if not exact_wording:
                    exact_wording = _find_best_excerpt(page_text, keywords)

                existing_candidates.append(
                    LedgerCandidate(
                        publisher=_domain_publisher(page.final_url or page.url),
                        published_date=pub_date,
                        exact_wording=exact_wording,
                        url=page.final_url or page.url,
                        title=page.title or t,
                        fetched_content=page_text,
                        is_primary_candidate=True,
                    )
                )
        except Exception:
            pass

    return existing_candidates, cited_brief


@observe(name="04_deterministic_verify")
async def step_04_verify(
    candidates: list[LedgerCandidate],
    *,
    verify_http: bool = True,
) -> tuple:
    """04 Verify: Strict deterministic Python verification."""
    return await verify_and_sort_ledger(candidates, verify_http=verify_http)


@observe(name="05_gemini_verdict")
async def step_05_verdict(
    claim: str,
    verified_rows: list[Any],
    cited_brief: str,
) -> dict[str, Any]:
    """05 Verdict: Google ADK Gemini agent classifies each repeat & overall claim against earliest source."""
    if not verified_rows:
        return {
            "overall_verdict": "NO SOURCE FOUND",
            "verdict_summary": (
                "No verified primary source or live corroborating record passed deterministic verification "
                "(HTTP 200, valid date, and verbatim quote check)."
            ),
            "node_evaluations": [],
            "user_claim_evaluation": {
                "verdict": "NO SOURCE FOUND",
                "diff_note": "No verified primary source found to substantiate this claim.",
                "highlighted_segments": [],
            },
        }

    earliest = verified_rows[0]
    rows_payload = [
        {
            "index": idx,
            "publisher": r.publisher,
            "published_date": r.published_date,
            "title": r.title,
            "url": r.url,
            "exact_wording": r.exact_wording,
        }
        for idx, r in enumerate(verified_rows)
    ]

    instruction = (
        "You are Step 05 (Verdict Comparator) of the Reality Check Engine.\n"
        "Compare every chronological repeat AND the user's input claim against the EARLIEST verified primary source (index 0).\n"
        "Allowed verdict labels (use ONLY these exact strings):\n"
        '- "MATCHES" (accurate to original primary source)\n'
        '- "ROUNDED" (numbers, percentages, or statistics exaggerated/simplified)\n'
        '- "CHANGED" (meaning, scope, causality, or timeframe altered over time)\n'
        '- "MISQUOTED" (attributed falsely or words twisted)\n'
        '- "NO SOURCE FOUND" (dead end / circular reporting / unsupported)\n\n'
        "Return valid JSON strictly matching:\n"
        "{\n"
        '  "overall_verdict": "MATCHES|ROUNDED|CHANGED|MISQUOTED|NO SOURCE FOUND",\n'
        '  "verdict_summary": "1-2 sentence crisp factual summary of what changed from original to user claim",\n'
        '  "node_evaluations": [\n'
        '    {"index": 0, "verdict": "MATCHES", "diff_note": "...", "highlighted_segments": ["exact phrase"]}\n'
        "  ],\n"
        '  "user_claim_evaluation": {\n'
        '    "verdict": "ROUNDED",\n'
        '    "diff_note": "...",\n'
        '    "highlighted_segments": ["exact substring from user claim"]\n'
        "  }\n"
        "}"
    )

    prompt = (
        f"User input claim:\n{claim}\n\n"
        f"Earliest verified source (index 0):\n"
        f"{earliest.publisher} ({earliest.published_date}): {earliest.exact_wording}\n\n"
        f"Cited research brief:\n{cited_brief[:1500]}\n\n"
        f"All chronological verified nodes:\n{json.dumps(rows_payload, indent=2)}"
    )

    result = await _run_adk_json_agent(
        agent_name="verdict_comparator_agent",
        instruction=instruction,
        prompt=prompt,
    )
    if result.get("overall_verdict") not in VALID_VERDICTS:
        result["overall_verdict"] = "CHANGED"
    return result


# ---------------------------------------------------------------------------
# Deterministic Demo / Fallback Dataset (still runs real Step 04 Python verifier!)
# ---------------------------------------------------------------------------

def _build_mock_bundle(claim: str) -> dict[str, Any]:
    low = claim.lower()

    if "remote" in low or "harvard" in low or "burnout" in low or "90%" in low:
        candidates = [
            LedgerCandidate(
                publisher="NBER / Stanford Working Paper",
                published_date="2023-07-24",
                title="Working from Home and Worker Productivity: Evidence from a Call Center Experiment",
                url="https://www.nber.org/papers/w31515",
                exact_wording=(
                    "We find that workers randomly assigned to work from home are 18% less productive than "
                    "in-office peers in self-paced data entry tasks, driven largely by selection and less on-the-job coaching."
                ),
                fetched_content=(
                    "Abstract: Working from Home and Worker Productivity. "
                    "We find that workers randomly assigned to work from home are 18% less productive than "
                    "in-office peers in self-paced data entry tasks, driven largely by selection and less on-the-job coaching. "
                    "Conversely, structured hybrid schedules showed zero productivity drop and reduced quit rates by 33%."
                ),
                is_primary_candidate=True,
            ),
            LedgerCandidate(
                publisher="Fortune Work",
                published_date="2023-08-14",
                title="New study finds fully remote workers 18% less productive than office peers",
                url="https://fortune.com/2023/08/14/remote-work-productivity-study-18-percent",
                exact_wording=(
                    "A widely cited working paper found fully remote workers were nearly 20% less productive "
                    "in entry-level call-center roles, sparking fresh return-to-office debates."
                ),
                fetched_content=(
                    "Return-to-office coverage: A widely cited working paper found fully remote workers were nearly 20% "
                    "less productive in entry-level call-center roles, sparking fresh return-to-office debates. "
                    "Tech executives continue to weigh hybrid mandates."
                ),
            ),
            LedgerCandidate(
                publisher="LinkedIn Viral Thread",
                published_date="2024-02-19",
                title="Why 2024 is the year remote work collapsed",
                url="https://www.linkedin.com/pulse/remote-work-productivity-2024-thread",
                exact_wording=(
                    "Recent Ivy League research shows almost every remote team is underperforming by double digits "
                    "while workplace burnout keeps climbing in 2024."
                ),
                fetched_content=(
                    "Opinion post: Recent Ivy League research shows almost every remote team is underperforming by double digits "
                    "while workplace burnout keeps climbing in 2024. Managers need people back on site."
                ),
            ),
            # Deliberate failed/hallucinated entry to showcase Step 04 dropping invalid citations
            LedgerCandidate(
                publisher="Unverified Viral Aggregator",
                published_date="2024-05-03",
                title="90% of remote employees failing KPIs",
                url="https://example-dead-blog.invalid/90-percent-remote-fail",
                exact_wording="Harvard confirmed 90% of remote employees fail.",
                fetched_content="Page body unavailable or unrelated advertisement.",
            ),
        ]
        atomic_claims = [
            "A Harvard study proved the findings.",
            "90% of remote workers are less productive.",
            "Burnout doubled among remote workers in 2024.",
        ]
        cited_brief = (
            "Tracing citations backward leads to a July 2023 Stanford/MIT/NBER working paper (w31515), not a Harvard study. "
            "The primary paper measured an 18% productivity gap strictly among fully remote, self-paced call-center workers in India—"
            "not 90% of all remote workers—and reported no finding that burnout doubled in 2024."
        )
        verdict_data = {
            "overall_verdict": "ROUNDED",
            "verdict_summary": (
                "An 18% productivity gap in a single 2023 Stanford/NBER call-center experiment was misattributed to Harvard, "
                "rounded to 'nearly 20%', and later inflated into '90% of remote workers' plus an unsupported 2024 burnout claim."
            ),
            "node_evaluations": [
                {
                    "index": 0,
                    "verdict": "MATCHES",
                    "diff_note": "Earliest primary paper: 18% lower productivity in one specific call-center cohort; hybrid had 0% drop.",
                    "highlighted_segments": ["18% less productive", "self-paced data entry tasks"],
                },
                {
                    "index": 1,
                    "verdict": "ROUNDED",
                    "diff_note": "Rounded 18% up to 'nearly 20%' and generalized headline beyond the experiment context.",
                    "highlighted_segments": ["nearly 20% less productive"],
                },
                {
                    "index": 2,
                    "verdict": "CHANGED",
                    "diff_note": "Shifted Stanford/NBER paper to 'Ivy League research', expanded to 'almost every remote team', and added 2024 burnout.",
                    "highlighted_segments": ["Ivy League research", "almost every remote team", "burnout keeps climbing in 2024"],
                },
            ],
            "user_claim_evaluation": {
                "verdict": "ROUNDED",
                "diff_note": "Exaggerates '18% productivity gap' into '90% of remote workers' and misattributes NBER/Stanford to Harvard.",
                "highlighted_segments": ["Harvard study", "90% of remote workers", "burnout doubled in 2024"],
            },
        }
        return {
            "atomic_claims": atomic_claims,
            "candidates": candidates,
            "cited_brief": cited_brief,
            "verdict_data": verdict_data,
        }

    if "openai" in low or "80%" in low or "software engineering" in low or "ceo" in low:
        candidates = [
            LedgerCandidate(
                publisher="Lex Fridman Podcast / Official Transcript",
                published_date="2023-03-25",
                title="Sam Altman: OpenAI CEO on GPT-4, ChatGPT, and the Future of AI",
                url="https://lexfridman.com/sam-altman-transcript",
                exact_wording=(
                    "Over a couple of generations of humanity, AI will transform a huge percentage of routine coding tasks, "
                    "meaning developers will operate at a much higher level of abstraction rather than disappearing overnight."
                ),
                fetched_content=(
                    "Transcript excerpt: Over a couple of generations of humanity, AI will transform a huge percentage of routine coding tasks, "
                    "meaning developers will operate at a much higher level of abstraction rather than disappearing overnight. "
                    "Software demand will actually expand as code becomes cheaper to write."
                ),
                is_primary_candidate=True,
            ),
            LedgerCandidate(
                publisher="TechBiz Daily",
                published_date="2024-04-08",
                title="AI leaders warn up to 80% of coding tasks could be automated",
                url="https://techbizdaily.example.com/ai-80-percent-coding-tasks",
                exact_wording=(
                    "Industry analysts estimate up to 80% of repetitive coding tasks may eventually be AI-assisted, "
                    "echoing earlier remarks from OpenAI leadership about higher abstraction."
                ),
                fetched_content=(
                    "Industry analysts estimate up to 80% of repetitive coding tasks may eventually be AI-assisted, "
                    "echoing earlier remarks from OpenAI leadership about higher abstraction."
                ),
            ),
            LedgerCandidate(
                publisher="Viral X / Social Recap",
                published_date="2025-01-17",
                title="OpenAI CEO admits 80% of software jobs gone in 2 years",
                url="https://social-recap.example.com/post/openai-80-jobs",
                exact_wording=(
                    "OpenAI's CEO basically admitted 80% of software engineers will be replaced within 24 months."
                ),
                fetched_content=(
                    "Breaking thread: OpenAI's CEO basically admitted 80% of software engineers will be replaced within 24 months. "
                    "Learn prompting now."
                ),
            ),
        ]
        atomic_claims = [
            "OpenAI's CEO made this admission directly.",
            "AI will eliminate 80% of all software engineering jobs.",
            "The elimination will happen within 2 years.",
        ]
        cited_brief = (
            "Primary transcript tracing shows OpenAI's CEO discussed transforming 'routine coding tasks' over a multi-decade horizon "
            "with developers moving up in abstraction—not eliminating 80% of software engineering jobs within 2 years."
        )
        verdict_data = {
            "overall_verdict": "MISQUOTED",
            "verdict_summary": (
                "Remarks about AI assisting with routine coding tasks over generations were conflated with a separate analyst "
                "task-automation estimate (80%) and twisted into a false quote predicting 80% engineer job loss in 2 years."
            ),
            "node_evaluations": [
                {
                    "index": 0,
                    "verdict": "MATCHES",
                    "diff_note": "Original primary transcript: refers to 'routine coding tasks' and higher abstraction, not mass layoffs.",
                    "highlighted_segments": ["routine coding tasks", "rather than disappearing overnight"],
                },
                {
                    "index": 1,
                    "verdict": "CHANGED",
                    "diff_note": "Introduced an 80% analyst estimate for coding tasks and loosely linked it to OpenAI leadership.",
                    "highlighted_segments": ["80% of repetitive coding tasks"],
                },
                {
                    "index": 2,
                    "verdict": "MISQUOTED",
                    "diff_note": "Rewrote '80% of repetitive coding tasks' into '80% of software engineers replaced' with an invented 24-month timeline.",
                    "highlighted_segments": ["80% of software engineers will be replaced", "within 24 months"],
                },
            ],
            "user_claim_evaluation": {
                "verdict": "MISQUOTED",
                "diff_note": "Falsely attributes an 80% job-elimination timeline ('within 2 years') to OpenAI's CEO.",
                "highlighted_segments": ["admitted", "eliminate 80% of all software engineering jobs", "within 2 years"],
            },
        }
        return {
            "atomic_claims": atomic_claims,
            "candidates": candidates,
            "cited_brief": cited_brief,
            "verdict_data": verdict_data,
        }

    # Generic fallback for arbitrary claims in mock mode -> NO SOURCE FOUND
    return {
        "atomic_claims": [claim.strip()],
        "candidates": [],
        "cited_brief": (
            "No primary institutional report, peer-reviewed paper, or live corroborated publisher record "
            "contained matching verbatim evidence for this statement."
        ),
        "verdict_data": {
            "overall_verdict": "NO SOURCE FOUND",
            "verdict_summary": (
                "No verified primary source or chronological repeat chain could be confirmed for this claim."
            ),
            "node_evaluations": [],
            "user_claim_evaluation": {
                "verdict": "NO SOURCE FOUND",
                "diff_note": "Dead end: no verified primary source found in live or demo index.",
                "highlighted_segments": [claim.strip()[:80]],
            },
        },
    }


def _assemble_timeline_response(
    *,
    claim: str,
    atomic_claims: list[str],
    verified_rows: list[Any],
    dropped_entries: list[DroppedEntry],
    cited_brief: str,
    verdict_data: dict[str, Any],
    total_candidates: int,
    mode: str,
    fallback_reason: Optional[str],
    duration_ms: int,
) -> CheckResponse:
    overall_verdict: VerdictType = verdict_data.get("overall_verdict", "NO SOURCE FOUND")
    if overall_verdict not in VALID_VERDICTS:
        overall_verdict = "CHANGED"

    eval_map = {
        ev.get("index"): ev
        for ev in (verdict_data.get("node_evaluations") or [])
        if isinstance(ev, dict)
    }

    timeline: list[TimelineNode] = []
    for idx, row in enumerate(verified_rows):
        ev = eval_map.get(idx, {})
        node_verdict = ev.get("verdict") if ev.get("verdict") in VALID_VERDICTS else (
            "MATCHES" if idx == 0 else overall_verdict
        )
        timeline.append(
            TimelineNode(
                id=f"node-{idx + 1}",
                role="PRIMARY_SOURCE" if idx == 0 else "INTERMEDIATE_REPEAT",
                publisher=row.publisher,
                title=row.title or row.publisher,
                published_date=row.published_date,
                url=row.url,
                exact_wording=row.exact_wording,
                verdict=node_verdict,
                diff_note=ev.get("diff_note") or (
                    "Earliest verified primary source found in trace." if idx == 0 else "Downstream repeat."
                ),
                highlighted_segments=ev.get("highlighted_segments") or [],
                http_status=row.http_status,
                quote_verified=row.quote_verified,
            )
        )

    user_eval = verdict_data.get("user_claim_evaluation") or {}
    user_verdict = (
        user_eval.get("verdict")
        if user_eval.get("verdict") in VALID_VERDICTS
        else overall_verdict
    )
    timeline.append(
        TimelineNode(
            id="node-user-claim",
            role="USER_CLAIM",
            publisher="Submitted Claim (Input)",
            title="Latest Viral / User Claim",
            published_date="Today",
            url=None,
            exact_wording=claim,
            verdict=user_verdict,
            diff_note=user_eval.get("diff_note") or verdict_data.get("verdict_summary", ""),
            highlighted_segments=user_eval.get("highlighted_segments") or [],
            http_status=None,
            quote_verified=True,
        )
    )

    if verified_rows:
        earliest = verified_rows[0]
        primary_source = PrimarySourceSummary(
            found=True,
            publisher=earliest.publisher,
            title=earliest.title or earliest.publisher,
            published_date=earliest.published_date,
            url=earliest.url,
            exact_wording=earliest.exact_wording,
            cited_brief=cited_brief,
        )
    else:
        primary_source = PrimarySourceSummary(
            found=False,
            cited_brief=cited_brief,
        )

    verification_summary = VerificationSummary(
        total_candidates=total_candidates,
        verified_count=len(verified_rows),
        dropped_count=len(dropped_entries),
        live_links_ok=sum(1 for r in verified_rows if r.http_status == 200),
        quotes_verified=sum(1 for r in verified_rows if r.quote_verified),
        dates_sorted=True,
    )

    return CheckResponse(
        claim=claim,
        atomic_claims=atomic_claims,
        verdict=overall_verdict,
        verdict_summary=verdict_data.get("verdict_summary", ""),
        primary_source=primary_source,
        timeline=timeline,
        dropped_entries=dropped_entries,
        verification_summary=verification_summary,
        langfuse_trace_url=_safe_langfuse_trace_url(),
        langfuse_dashboard_url=os.getenv("LANGFUSE_HOST") or "https://cloud.langfuse.com",
        mode=mode,  # type: ignore[arg-type]
        fallback_reason=fallback_reason,
        duration_ms=duration_ms,
    )


async def _emit(cb: StepCallback, step: PipelineStepId, status: str, detail: str) -> None:
    if cb is not None:
        await cb(step, status, detail)


@observe(name="reality_check_pipeline")
async def run_reality_check(
    claim: str,
    *,
    mock_mode: bool = False,
    fallback_to_mock: bool = True,
    on_step: StepCallback = None,
) -> CheckResponse:
    """Execute the 6-step Reality Check Engine pipeline sequentially."""
    started = time.perf_counter()
    clean_claim = claim.strip()

    has_tinyfish = bool(os.getenv("TINYFISH_API_KEY", "").strip())
    has_gemini = bool(os.getenv("GEMINI_API_KEY", "").strip())

    fallback_reason: Optional[str] = None
    use_mock = mock_mode
    mode_label = "mock" if mock_mode else "live"

    if not use_mock and (not has_tinyfish or not has_gemini):
        missing = []
        if not has_tinyfish:
            missing.append("TINYFISH_API_KEY")
        if not has_gemini:
            missing.append("GEMINI_API_KEY")
        reason = f"Missing API key(s): {', '.join(missing)}"
        if not fallback_to_mock:
            raise RuntimeError(reason)
        use_mock = True
        mode_label = "fallback_mock"
        fallback_reason = f"{reason}. Switched to Demo Mode."

    if not use_mock:
        try:
            # 01 Split
            await _emit(on_step, "01_split", "active", "Splitting claim with Google ADK (Gemini)...")
            split_out = await step_01_split(clean_claim)
            atomic_claims = split_out.get("atomic_claims") or [clean_claim]
            search_queries = split_out.get("search_queries") or [clean_claim]
            keywords = split_out.get("keywords") or clean_claim.split()[:6]
            await _emit(on_step, "01_split", "done", f"Split into {len(atomic_claims)} atomic statement(s).")

            async with AsyncTinyFish(api_key=os.getenv("TINYFISH_API_KEY")) as tf_client:
                # 02 Ledger
                await _emit(on_step, "02_ledger", "active", "Building repeat ledger with TinyFish Search & Fetch...")
                candidates = await step_02_ledger(tf_client, clean_claim, search_queries, keywords)
                await _emit(on_step, "02_ledger", "done", f"Collected {len(candidates)} candidate page(s).")

                # 03 Trace
                await _emit(on_step, "03_trace", "active", "Tracing citations backward with TinyResearch...")
                candidates, cited_brief = await step_03_trace(tf_client, clean_claim, candidates, keywords)
                await _emit(on_step, "03_trace", "done", "Citation trace & brief complete.")

            # 04 Verify
            await _emit(on_step, "04_verify", "active", "Running deterministic quote, HTTP 200 & date checks...")
            verified_rows, dropped_entries = await step_04_verify(candidates, verify_http=True)
            await _emit(
                on_step,
                "04_verify",
                "done",
                f"Verified {len(verified_rows)} row(s), dropped {len(dropped_entries)}.",
            )

            # 05 Verdict
            await _emit(on_step, "05_verdict", "active", "Comparing wording shifts with Gemini ADK...")
            verdict_data = await step_05_verdict(clean_claim, verified_rows, cited_brief)
            await _emit(on_step, "05_verdict", "done", f"Verdict: {verdict_data.get('overall_verdict')}.")

            # 06 Show
            await _emit(on_step, "06_show", "active", "Flushing Langfuse trace & assembling timeline...")
            duration_ms = int((time.perf_counter() - started) * 1000)
            response = _assemble_timeline_response(
                claim=clean_claim,
                atomic_claims=atomic_claims,
                verified_rows=verified_rows,
                dropped_entries=dropped_entries,
                cited_brief=cited_brief,
                verdict_data=verdict_data,
                total_candidates=len(candidates),
                mode=mode_label,
                fallback_reason=fallback_reason,
                duration_ms=duration_ms,
            )
            _safe_langfuse_flush()
            await _emit(on_step, "06_show", "done", "Timeline ready.")
            return response

        except Exception as exc:
            if not fallback_to_mock:
                raise
            mode_label = "fallback_mock"
            fallback_reason = f"Live API fallback triggered ({type(exc).__name__}: {str(exc)[:140]})."

    # Demo / Fallback Mock Path (executes real Step 04 Python verifier on mock fetched pages)
    mock_bundle = _build_mock_bundle(clean_claim)

    await _emit(on_step, "01_split", "active", "Splitting claim into atomic statements...")
    await asyncio.sleep(0.18)
    await _emit(on_step, "01_split", "done", f"Split into {len(mock_bundle['atomic_claims'])} atomic statement(s).")

    await _emit(on_step, "02_ledger", "active", "Building chronological repeat ledger...")
    await asyncio.sleep(0.22)
    await _emit(on_step, "02_ledger", "done", f"Collected {len(mock_bundle['candidates'])} candidate page(s).")

    await _emit(on_step, "03_trace", "active", "Tracing citations to primary source...")
    await asyncio.sleep(0.22)
    await _emit(on_step, "03_trace", "done", "Primary source brief assembled.")

    await _emit(on_step, "04_verify", "active", "Running deterministic Python quote & date verifier...")
    verified_rows, dropped_entries = await step_04_verify(
        mock_bundle["candidates"],
        verify_http=False,
    )
    await _emit(
        on_step,
        "04_verify",
        "done",
        f"Verified {len(verified_rows)} row(s), dropped {len(dropped_entries)}.",
    )

    await _emit(on_step, "05_verdict", "active", "Classifying wording shifts & verdict...")
    await asyncio.sleep(0.15)
    await _emit(on_step, "05_verdict", "done", f"Verdict: {mock_bundle['verdict_data']['overall_verdict']}.")

    await _emit(on_step, "06_show", "active", "Rendering timeline & observability metadata...")
    duration_ms = int((time.perf_counter() - started) * 1000)
    response = _assemble_timeline_response(
        claim=clean_claim,
        atomic_claims=mock_bundle["atomic_claims"],
        verified_rows=verified_rows,
        dropped_entries=dropped_entries,
        cited_brief=mock_bundle["cited_brief"],
        verdict_data=mock_bundle["verdict_data"],
        total_candidates=len(mock_bundle["candidates"]),
        mode=mode_label,
        fallback_reason=fallback_reason,
        duration_ms=duration_ms,
    )
    _safe_langfuse_flush()
    await _emit(on_step, "06_show", "done", "Timeline ready.")
    return response
