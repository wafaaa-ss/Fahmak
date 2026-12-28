"""Local, single-worker synthetic demo."""
from dataclasses import dataclass, replace
import hashlib
import os
import re
from pathlib import Path
import secrets
from tempfile import TemporaryDirectory
from threading import Lock
from typing import Literal
import time
import wave

from contextlib import asynccontextmanager
from fastapi import FastAPI, UploadFile, Cookie, Response, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from ai.src.preprocessing.text_normalizer import normalize_arabic
from ai.src.speech.semantic_validation import confirm_question
from ai.src.speech.speech_service import SpeechService, DEFAULT_ADAPTER
from .policy import Question, Reply, respond, technical
from . import policy, reviews, runtime
from ai.src.llm.service import VERSION

os.environ.setdefault("HF_HUB_OFFLINE", "1")
FIXTURES = os.getenv("FAHMAK_SCRIPTED_DEMO") == "1"
AZURE_PRESENT = all(os.getenv(name, "").strip() for name in
                    ("AZURE_OPENAI_API_KEY", "AZURE_OPENAI_ENDPOINT"))
REVIEW = (not FIXTURES and os.getenv("FAHMAK_LLM_REVIEW") == "1"
          and reviews.configured and AZURE_PRESENT and os.getenv("FAHMAK_PROMPT", "V2") in ("V2", "V3"))
ADAPTER = Path(os.getenv("FAHMAK_WHISPER_ADAPTER", str(DEFAULT_ADAPTER)))
speech = SpeechService(adapter_path=ADAPTER, local_files_only=True)
@asynccontextmanager
async def lifespan(app):
    if os.getenv("FAHMAK_PRELOAD_SPEECH") == "1" and not runtime.LOW_MEMORY and not FIXTURES:
        speech.load()
    yield


app = FastAPI(lifespan=lifespan, title="Fahmak synthetic MVP", version="1.0")
app.include_router(reviews.router)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_credentials=True, allow_methods=["GET", "POST"], allow_headers=["Content-Type"])


@dataclass(frozen=True)
class PendingTranscript:
    expires: float
    owner: bytes
    draft: dict
    reviewed_text: str | None = None
    revision_required: str | None = None
    rejected_text: str | None = None


pending: dict[str, PendingTranscript] = {}
lock = Lock()


class Transcript(BaseModel):
    draft_id: str
    raw_text: str
    text: str
    decision: str
    requires_confirmation: bool = True
    review_status: Literal["unreviewed"] = "unreviewed"


class TranscriptReview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    draft_id: str = Field(pattern=r"^[a-f0-9]{32}$", strict=True)
    action: Literal["confirm", "uncertain", "reject"]
    text: str = Field(max_length=500, strict=True)


class ReviewReceipt(BaseModel):
    draft_id: str
    review_status: Literal["confirmed_unchanged", "confirmed_corrected", "correction_required"]
    reviewed_text: str | None = None


def owned_draft(ident, cookie):
    # Called under lock, including consumption or rotation.
    entry = pending.get(ident)
    if (entry and entry.expires > time.monotonic() and cookie
            and secrets.compare_digest(entry.owner, hashlib.sha256(cookie.encode()).digest())):
        return entry


def same_words(left, right):
    return re.findall(r"\w+", normalize_arabic(left)) == re.findall(r"\w+", normalize_arabic(right))


def failure(code, status=503):
    return JSONResponse(technical(code).model_dump(), status_code=status)


@app.exception_handler(RequestValidationError)
async def invalid_request(request, exc):
    return failure("invalid_request", 422)


@app.get("/health")
def health():
    capacity = reviews.available()
    return dict(status="ok", mode="scripted" if FIXTURES else "classifier",
                **runtime.inventory(speech, ADAPTER),
                speech_device=getattr(speech, "device", None), process_available=True, azure_config_present=AZURE_PRESENT,
                azure_connectivity="unverified",
                review_configured=reviews.configured,
                review_available=capacity,
                azure_requests_remaining=policy.remaining,
                dynamic_generation=("disabled" if not REVIEW or not capacity else
                                    "conditional_per_question" if policy.remaining else "budget_exhausted"),
                prompt=os.getenv("FAHMAK_PROMPT","V2") if os.getenv("FAHMAK_PROMPT","V2") in ("V2","V3") else "invalid",
                model_version=VERSION, llm_review_enabled=REVIEW and reviews.available(),
                generated_display_policy="human_approval_only")


@app.post("/api/v1/transcribe", response_model=Transcript,
          responses={503: {"model": Reply}, 422: {"model": Reply}})
def transcribe(audio: UploadFile, response: Response):
    return decode_upload(audio, response, preview=False)


@app.post("/api/v1/transcribe/preview")
def preview_audio(audio: UploadFile, response: Response):
    # Hypotheses have no owner cookie, draft ID or path to approval.
    response.headers["Cache-Control"] = "no-store"
    return decode_upload(audio, response, preview=True)


def decode_upload(audio, response, *, preview):
    if not (ADAPTER / "adapter_model.safetensors").is_file():
        return failure("speech_unavailable")
    try:
        content = audio.file.read(5_000_001)
        if len(content) > 5_000_000:
            return failure("audio_too_large", 413)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "question.wav"
            path.write_bytes(content)
            with wave.open(str(path), "rb") as wav:
                if (wav.getnchannels() not in (1, 2) or wav.getsampwidth() != 2
                        or not 8000 <= wav.getframerate() <= 48000
                        or not 0 < wav.getnframes() <= 30 * wav.getframerate()):
                    return failure("invalid_audio", 422)
                frames = wav.readframes(wav.getnframes())
                if len(frames) != wav.getnframes() * wav.getnchannels() * 2 or not any(frames):
                    return failure("invalid_audio", 422)
                # Strip ancillary chunks before invoking the team's decoder.
                params = wav.getparams()
            with wave.open(str(path), "wb") as clean:
                clean.setparams(params)
                clean.writeframes(frames)
            if preview:
                if params.nframes > 10 * params.framerate:
                    return failure("invalid_audio", 422)
                if runtime.LOW_MEMORY:
                    return failure("speech_unavailable")
                return {"text": speech.transcribe_raw(path)}
            draft = runtime.transcribe(speech, path)
    except (wave.Error, EOFError):
        return failure("invalid_audio", 422)
    except Exception:
        return failure("speech_unavailable")
    token = secrets.token_hex(32)
    ident = secrets.token_hex(16)
    with lock:
        now = time.monotonic()
        for key in list(pending):
            if pending[key].expires <= now:
                del pending[key]
        if len(pending) >= 64:
            return failure("busy")
        pending[ident] = PendingTranscript(now + 300, hashlib.sha256(token.encode()).digest(), draft)
    response.set_cookie("fahmak_review", token, httponly=True, samesite="strict", max_age=300)
    response.headers["Cache-Control"] = "no-store"
    return Transcript(draft_id=ident, raw_text=draft["raw_text"], text=draft["text"],
                      decision=draft["decision"])


@app.post("/api/v1/transcripts/review", response_model=ReviewReceipt,
          responses={409: {"model": Reply}, 422: {"model": Reply}})
def review_transcript(data: TranscriptReview, response: Response,
                      fahmak_review: str | None = Cookie(default=None)):
    response.headers["Cache-Control"] = "no-store"
    with lock:
        saved = owned_draft(data.draft_id, fahmak_review)
        if not saved:
            return failure("invalid_or_expired_draft", 409)
        draft = saved.draft
        raw = draft["raw_text"]
        uncertain = (draft.get("decision") == "CLARIFY" or draft.get("ambiguous")
                     or draft.get("asr_certain") is False)
        blocked = [saved.revision_required, saved.rejected_text]
        if uncertain:
            blocked.extend([raw, draft.get("text", raw)])
        if data.action != "confirm":
            status = "correction_required"
            updated = replace(saved, reviewed_text=None, rejected_text=data.text)
        elif not data.text.strip() or any(same_words(data.text, t) for t in blocked if t is not None):
            status = "correction_required"
            updated = replace(saved, reviewed_text=None)
        else:
            status = "confirmed_unchanged" if data.text == raw else "confirmed_corrected"
            updated = replace(saved, reviewed_text=data.text)

        # Never extend the recording's lifetime or reuse a previous review ID.
        del pending[data.draft_id]
        ident = secrets.token_hex(16)
        pending[ident] = updated
        return ReviewReceipt(draft_id=ident, review_status=status, reviewed_text=updated.reviewed_text)


@app.post("/api/v1/responses/generate", response_model=Reply,
          responses={503: {"model": Reply}, 429: {"model": Reply}, 422: {"model": Reply}})
def generate(data: Question, response: Response, fahmak_review: str | None = Cookie(default=None),
             fahmak_owner: str | None = Cookie(default=None)):
    response.headers["Cache-Control"] = "no-store"
    if data.draft_id:
        with lock:
            saved = owned_draft(data.draft_id, fahmak_review)
            if not saved:
                return failure("invalid_or_expired_draft", 409)
            if saved.reviewed_text != data.question:
                pending[data.draft_id] = replace(saved, reviewed_text=None)
                return Reply(status="clarification_required", reason="transcript_review_required",
                             original_question=saved.revision_required or saved.draft["raw_text"],
                             draft_id=data.draft_id)
            try:
                confirm_question(data.question, data.confirmed, draft=saved.draft)
            except ValueError:
                return Reply(status="clarification_required", reason="confirm_or_correct_transcript",
                             original_question=saved.reviewed_text, draft_id=data.draft_id)
            del pending[data.draft_id]
    try:
        result = respond(data, fixtures=FIXTURES, review_enabled=REVIEW and reviews.available(),
                         reviewed_text=saved.reviewed_text if data.draft_id else None,
                         submit_review=lambda q, d: reviews.submit(q, d, response, fahmak_owner))
    except HTTPException:
        raise
    except Exception:
        return failure("component_unavailable")
    if result.status == "technical_error":
        response.status_code = {"rate_limited": 429, "timeout": 504}.get(result.reason, 503)
    if result.status == "clarification_required":
        result.original_question = data.question
        if data.draft_id:
            # Rotate the consumed identifier without renewing its owner or TTL.
            with lock:
                if saved.expires <= time.monotonic() or len(pending) >= 64:
                    return failure("draft_unavailable", 409)
                result.draft_id = secrets.token_hex(16)
                pending[result.draft_id] = replace(saved, reviewed_text=None, revision_required=data.question)
    return result
