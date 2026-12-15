from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field

VerdictType = Literal[
    "MATCHES",
    "ROUNDED",
    "CHANGED",
    "MISQUOTED",
    "NO SOURCE FOUND",
]

TimelineRole = Literal["PRIMARY_SOURCE", "INTERMEDIATE_REPEAT", "USER_CLAIM"]

PipelineStepId = Literal[
    "01_split",
    "02_ledger",
    "03_trace",
    "04_verify",
    "05_verdict",
    "06_show",
]


class CheckRequest(BaseModel):
    claim: str = Field(..., min_length=5, max_length=2000, description="Claim or viral statement to verify")
    mock_mode: bool = Field(default=False, description="Force deterministic demo/mock mode")
    fallback_to_mock: bool = Field(
        default=True,
        description="Fallback to demo mode if live APIs fail or keys are missing/rate-limited",
    )


class LedgerCandidate(BaseModel):
    publisher: str
    published_date: str
    exact_wording: str
    url: str
    title: str = ""
    fetched_content: str = ""
    is_primary_candidate: bool = False


class VerifiedLedgerRow(BaseModel):
    publisher: str
    published_date: str  # Normalized YYYY-MM-DD
    exact_wording: str
    url: str
    title: str = ""
    is_primary_candidate: bool = False
    http_status: Optional[int] = None
    quote_verified: bool = False
    match_type: str = "not_found"


class DroppedEntry(BaseModel):
    publisher: str
    url: str
    published_date: str
    reason: str


class TimelineNode(BaseModel):
    id: str
    role: TimelineRole
    publisher: str
    title: str
    published_date: str
    url: Optional[str] = None
    exact_wording: str
    verdict: VerdictType
    diff_note: str
    highlighted_segments: list[str] = Field(default_factory=list)
    http_status: Optional[int] = None
    quote_verified: bool = False


class PrimarySourceSummary(BaseModel):
    found: bool
    publisher: Optional[str] = None
    title: Optional[str] = None
    published_date: Optional[str] = None
    url: Optional[str] = None
    exact_wording: Optional[str] = None
    cited_brief: str = ""


class VerificationSummary(BaseModel):
    total_candidates: int
    verified_count: int
    dropped_count: int
    live_links_ok: int
    quotes_verified: int
    dates_sorted: bool


class CheckResponse(BaseModel):
    claim: str
    atomic_claims: list[str]
    verdict: VerdictType
    verdict_summary: str
    primary_source: PrimarySourceSummary
    timeline: list[TimelineNode]
    dropped_entries: list[DroppedEntry] = Field(default_factory=list)
    verification_summary: VerificationSummary
    langfuse_trace_url: Optional[str] = None
    langfuse_dashboard_url: str = "https://cloud.langfuse.com"
    mode: Literal["live", "mock", "fallback_mock"] = "live"
    fallback_reason: Optional[str] = None
    duration_ms: int = 0


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    history: list[ChatMessage] = Field(default_factory=list, max_length=20)
    claim_context: Optional[str] = Field(default=None, max_length=4000)


class ChatResponse(BaseModel):
    message: str


class SampleClaim(BaseModel):
    id: str
    label: str
    tag: VerdictType
    claim: str
