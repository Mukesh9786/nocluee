"""FastAPI entrypoint for the Reality Check Engine."""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from models import (
    ChatRequest,
    ChatResponse,
    CheckRequest,
    CheckResponse,
    PipelineStepId,
    SampleClaim,
)
from pipeline import SAMPLE_CLAIMS, chat_with_reality_check_assistant, run_reality_check

# Load root .env before importing/using SDK clients
ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")
if os.getenv("LANGFUSE_HOST") and not os.getenv("LANGFUSE_BASE_URL"):
    os.environ["LANGFUSE_BASE_URL"] = os.environ["LANGFUSE_HOST"]

app = FastAPI(
    title="Reality Check Engine API",
    description="6-step claim provenance & wording drift tracer powered by Google ADK, TinyFish, and Langfuse.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health() -> dict[str, object]:
    return {
        "status": "ok",
        "tinyfish_configured": bool(os.getenv("TINYFISH_API_KEY", "").strip()),
        "gemini_configured": bool(os.getenv("GEMINI_API_KEY", "").strip()),
        "langfuse_configured": bool(
            os.getenv("LANGFUSE_PUBLIC_KEY", "").strip()
            and os.getenv("LANGFUSE_SECRET_KEY", "").strip()
        ),
        "langfuse_dashboard_url": os.getenv("LANGFUSE_HOST") or "https://cloud.langfuse.com",
    }


@app.get("/api/samples", response_model=list[SampleClaim])
async def get_samples() -> list[SampleClaim]:
    return SAMPLE_CLAIMS


@app.post("/api/check", response_model=CheckResponse)
async def check_claim(payload: CheckRequest) -> CheckResponse:
    try:
        return await run_reality_check(
            payload.claim,
            mock_mode=payload.mock_mode,
            fallback_to_mock=payload.fallback_to_mock,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Pipeline failed: {exc}") from exc


@app.post("/api/check/stream")
async def check_claim_stream(payload: CheckRequest) -> StreamingResponse:
    """Stream live 6-step pipeline progress as Server-Sent Events, followed by the final CheckResponse."""
    queue: asyncio.Queue[str | None] = asyncio.Queue()

    async def on_step(step: PipelineStepId, status: str, detail: str) -> None:
        event_payload = json.dumps({"step": step, "status": status, "detail": detail})
        await queue.put(f"event: step\ndata: {event_payload}\n\n")

    async def worker() -> None:
        try:
            result = await run_reality_check(
                payload.claim,
                mock_mode=payload.mock_mode,
                fallback_to_mock=payload.fallback_to_mock,
                on_step=on_step,
            )
            await queue.put(f"event: result\ndata: {result.model_dump_json()}\n\n")
        except Exception as exc:
            err_payload = json.dumps({"detail": str(exc)})
            await queue.put(f"event: error\ndata: {err_payload}\n\n")
        finally:
            await queue.put(None)

    async def event_generator():
        task = asyncio.create_task(worker())
        try:
            while True:
                chunk = await queue.get()
                if chunk is None:
                    break
                yield chunk
        finally:
            if not task.done():
                task.cancel()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/api/chat", response_model=ChatResponse)
async def chat(payload: ChatRequest) -> ChatResponse:
    try:
        return await chat_with_reality_check_assistant(
            message=payload.message,
            history=payload.history,
            claim_context=payload.claim_context,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Chat failed: {exc}") from exc
