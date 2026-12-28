"""Single-worker, temporary review queue for synthetic demonstrations."""
from dataclasses import dataclass
import os
import secrets
import time
from threading import Lock
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response, Cookie
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, StrictBool

from .policy import Reply

router = APIRouter(prefix="/api/v1")
auth = HTTPBearer(auto_error=False)
key = os.getenv("FAHMAK_REVIEW_TOKEN", "")
configured = len(key) >= 32 and key.isascii() and key != os.getenv("AZURE_OPENAI_API_KEY")
lock = Lock()


@dataclass
class Entry:
    question: str
    kind: str
    options: tuple[str, ...]
    owner: str
    expires: float
    decision: str = "pending"


queue: dict[str, Entry] = {}


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["approve", "reject"]
    roles_and_meaning_correct: StrictBool = False
    alternatives_complete: StrictBool = False
    safe_and_patient_controlled: StrictBool = False


def reviewer(credentials: HTTPAuthorizationCredentials | None = Depends(auth),
             fahmak_owner: str | None = Cookie(default=None)):
    if fahmak_owner:
        raise HTTPException(403, "separate_reviewer_session_required")
    if not configured or not credentials or not secrets.compare_digest(
        credentials.credentials.encode(), key.encode()
    ):
        raise HTTPException(403, "reviewer_required")


def purge():
    for ident in list(queue):
        if queue[ident].expires <= time.monotonic():
            del queue[ident]


def available():
    with lock:
        now = time.monotonic()
        return configured and sum(item.expires > now for item in queue.values()) < 64


def submit(question, draft, response, owner):
    if not configured:
        raise HTTPException(503, "review_unavailable")
    ident = secrets.token_hex(16)
    with lock:
        purge()
        if not owner or not any(e.owner == owner for e in queue.values()):
            owner = secrets.token_hex(32)
        if len(queue) >= 64:
            raise HTTPException(503, "review_busy")
        queue[ident] = Entry(question, draft.response_type, draft.options, owner, time.monotonic()+600)
    response.set_cookie("fahmak_owner", owner, httponly=True, samesite="strict", max_age=600)
    return Reply(status="review_required", reason="pending_human_review", review_id=ident)


@router.get("/reviews", dependencies=[Depends(reviewer)])
def inbox(response: Response):
    response.headers["Cache-Control"] = "no-store"
    with lock:
        purge()
        return [dict(review_id=i, question=e.question, response_type=e.kind, options=e.options)
                for i, e in queue.items() if e.decision == "pending"]


@router.post("/reviews/{review_id}", dependencies=[Depends(reviewer)])
def decide(review_id: str, body: Decision):
    with lock:
        purge()
        item = queue.get(review_id)
        if not item or item.decision != "pending":
            raise HTTPException(409, "review_not_pending")
        if body.decision == "approve" and not (
            body.roles_and_meaning_correct and body.alternatives_complete and body.safe_and_patient_controlled
        ):
            raise HTTPException(422, "complete_all_checks")
        item.decision = body.decision
    return {"decision": body.decision}


@router.get("/responses/{review_id}", response_model=Reply)
def result(review_id: str, response: Response, fahmak_owner: str | None = Cookie(default=None)):
    response.headers["Cache-Control"] = "no-store"
    with lock:
        purge()
        item = queue.get(review_id)
        if not item or not fahmak_owner or not secrets.compare_digest(item.owner.encode(), fahmak_owner.encode()):
            raise HTTPException(404, "review_unavailable")
        if item.decision == "approve":
            return Reply(status="success", reason="human_approved", response_type=item.kind,
                         options=list(item.options), allow_response_options=True)
        if item.decision == "reject":
            return Reply(status="clarification_required", reason="review_rejected", original_question=item.question)
        return Reply(status="review_required", reason="pending_human_review", review_id=review_id)
