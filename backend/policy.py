"""Narrow synthetic demonstration policy. Nothing here grants LLM display permission."""
import json
from typing import Literal

from jsonschema import Draft202012Validator
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from ai.src.classification.intent_router import Verdict, route_question
from ai.src.llm.service import ROOT, Generator
from ai.src.llm.semantic_validation import validate_response
from ai.src.preprocessing.text_normalizer import normalize_arabic

SCHEMA = Draft202012Validator(json.loads((ROOT / "schemas/response_schema.json").read_bytes()))


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=1, max_length=500, strict=True)
    confirmed: StrictBool = False
    draft_id: str | None = Field(default=None, pattern=r"^[a-f0-9]{32}$")


class Reply(BaseModel):
    status: Literal["success", "clarification_required", "unsupported", "review_required", "technical_error"]
    response_type: Literal["single_choice", "multiple_choice"] | None = None
    options: list[str] = Field(default_factory=list)
    allow_response_options: bool = False
    review_id: str | None = None
    reason: str


# Exact text + matching intent only. Never use fuzzy matching for display.
LIBRARY = {
    "بدك تشرب مي؟": ("WATER_REQUEST", "single_choice", ("بدي أشرب مي", "ما بدي أشرب مي")),
    "وين بتحس بوجع؟": ("PAIN_LOCATION", "multiple_choice",
                       ("براسي", "ببطني", "بظهري", "بمكان تاني")),
}
DYNAMIC = {"بدك مي باردة ولا عادية؟": "WATER_REQUEST"}
INTENTS = {q: entry[0] for q, entry in LIBRARY.items()} | DYNAMIC


class ScriptVerifier:
    def verify(self, question, candidate_intent):
        expected = INTENTS.get(normalize_arabic(question))
        return Verdict("single", expected) if expected else Verdict("ambiguous")


def scripted_candidate(question):
    # Offline UI fixtures only. Unknown wording never becomes a candidate.
    q = normalize_arabic(question)
    intent = INTENTS.get(q)
    if q == "شو الدوا المناسب؟":
        intent = "OTHER"
    return dict(intent=intent, margin=None, reason="outside_demo",
                route="classifier_candidate" if intent else "clarification")


def technical(code):
    return Reply(status="technical_error", reason=code)


def respond(data, *, fixtures, review_enabled, submit_review=None):
    q = normalize_arabic(data.question)
    if not any(c.isalpha() for c in q):
        return Reply(status="clarification_required", reason="invalid_question")
    decision = route_question(
        data.question, source="asr" if data.draft_id else "text",
        asr_certain=data.confirmed if data.draft_id else None,
        verifier=ScriptVerifier(), classifier=scripted_candidate if fixtures else None,
    )
    route = decision["route"]
    if decision["reason"] == "inference_unavailable":
        return technical("classifier_unavailable")
    if route == "unsupported":
        return Reply(status="unsupported", reason="outside_scope")
    if (route != "confirmed_single" or decision["verification_status"] != "verified"
            or INTENTS.get(q) != decision["candidate_intent"]):
        return Reply(status="clarification_required", reason="check_question")
    if not data.confirmed:
        return Reply(status="review_required", reason="confirm_question")
    if q in LIBRARY:
        _, kind, labels = LIBRARY[q]
        payload = dict(status="success", response_type=kind, options=list(labels))
        if not SCHEMA.is_valid(payload):
            return technical("library_invalid")
        return Reply(**payload, allow_response_options=True, reason="demo_library")
    if fixtures or not review_enabled or q not in DYNAMIC or submit_review is None:
        return Reply(status="review_required", reason="generation_disabled")
    try:
        with Generator() as generator:
            draft = generator.generate(data.question, generation_approved=True)
    except (ValueError, OSError):
        return technical("generator_unavailable")
    if draft.status == "technical_error":
        return technical(draft.error)
    if draft.question != data.question:
        return technical("draft_question_mismatch")
    check = validate_response(data.question, dict(
        status=draft.status, response_type=draft.response_type, options=list(draft.options)
    ), SCHEMA)
    if not check.valid:
        return technical(check.reason)
    if draft.status in ("unsupported", "clarification_required"):
        return Reply(status=draft.status, reason="no_options")
    return submit_review(data.question, draft)
