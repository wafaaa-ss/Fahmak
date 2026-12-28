"""Narrow synthetic demonstration policy. Nothing here grants LLM display permission."""
import json
import re
from typing import Literal

from jsonschema import Draft202012Validator
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from ai.src.classification.intent_router import Verdict, route_question
from ai.src.llm.service import ROOT, Generator
from ai.src.llm.semantic_validation import TrustedExpectations, validate_response
from ai.src.preprocessing.text_normalizer import normalize_arabic

from .runtime import model_slot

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
    draft_id: str | None = None
    original_question: str | None = None
    failure_stage: Literal["routing", "eligibility", "azure", "validation", "configuration"] | None = None


# Exact text + matching intent only. Never use fuzzy matching for display.
LIBRARY = {
    "بدك تشرب مي؟": ("WATER_REQUEST", "single_choice", ("بدي أشرب مي", "ما بدي أشرب مي")),
    "وين بتحس بوجع؟": ("PAIN_LOCATION", "multiple_choice",
                       ("براسي", "ببطني", "بظهري", "بمكان تاني")),
}
# Closed grammar for a single water preference. No arbitrary slot text.
WATER_CHOICE = re.compile(
    r"(?:بدك|بتحب|بتفضل) (مي|مية|ماء) (باردة|عادية|فاترة) "
    r"(?:ولا|أو) (?:\1 )?(باردة|عادية|فاترة)[؟?]?"
)


def verified_intent(q):
    if q in LIBRARY:
        return LIBRARY[q][0]
    match = WATER_CHOICE.fullmatch(q)
    if match and match[2] != match[3]:
        return "WATER_REQUEST"


class ScopeVerifier:
    """Question-only library and closed grammar. Abstain outside this scope."""

    def verify_independent(self, question: str) -> Verdict:
        expected = verified_intent(normalize_arabic(question))
        return Verdict("single", expected) if expected else Verdict("ambiguous")


def scripted_candidate(question):
    # Offline UI fixtures only. Unknown wording never becomes a candidate.
    q = normalize_arabic(question)
    intent = verified_intent(q)
    if q == "شو الدوا المناسب؟":
        intent = "OTHER"
    return dict(intent=intent, margin=None, reason="outside_demo",
                route="classifier_candidate" if intent else "clarification")


def technical(code, stage="validation"):
    return Reply(status="technical_error", reason=code, failure_stage=stage)


def respond(data, *, fixtures, review_enabled, submit_review=None, reviewed_text=None):
    if not data.confirmed:
        return Reply(status="review_required", reason="confirm_question")
    if data.draft_id and reviewed_text != data.question:
        return Reply(status="clarification_required", reason="transcript_review_required")
    q = normalize_arabic(data.question)
    if not any(c.isalpha() for c in q):
        return Reply(status="clarification_required", reason="invalid_question")
    # The owner has explicitly reviewed these words. No ASR quality claim.
    with model_slot():
        decision = route_question(
            data.question, source="text",
            verifier=ScopeVerifier(), classifier=scripted_candidate if fixtures else None,
        )
    route = decision["route"]
    if decision["reason"] == "inference_unavailable":
        return technical("classifier_unavailable", "routing")
    if route == "unsupported":
        return Reply(status="unsupported", reason="outside_scope", failure_stage="routing")
    expected_intent = verified_intent(q)
    if (route != "confirmed_single" or decision["verification_status"] != "verified"
            or not expected_intent or expected_intent != decision["candidate_intent"]):
        reason = decision["reason"]
        stage = "eligibility" if reason == "verifier_ambiguous" else "routing"
        return Reply(status="clarification_required", reason=reason, failure_stage=stage)
    if q in LIBRARY:
        _, kind, labels = LIBRARY[q]
        payload = dict(status="success", response_type=kind, options=list(labels))
        if not SCHEMA.is_valid(payload):
            return technical("library_invalid")
        return Reply(**payload, allow_response_options=True, reason="demo_library")
    if fixtures or not review_enabled or submit_review is None:
        return Reply(status="review_required", reason="generation_disabled", failure_stage="eligibility")
    # Only the exclusive choice type is known. No trusted literal answer labels.
    expected = TrustedExpectations(data.question, "single_choice")
    try:
        with Generator() as generator:
            draft = generator.generate(data.question, generation_approved=True, expected=expected)
    except (ValueError, OSError):
        return technical("generator_unavailable", "configuration")
    if draft.status == "technical_error":
        provider = draft.error in {"transport", "timeout", "rate_limited", "provider_error"}
        return technical(draft.error, "azure" if provider else "validation")
    if draft.question != data.question:
        return technical("draft_question_mismatch")
    check = validate_response(data.question, dict(
        status=draft.status, response_type=draft.response_type, options=list(draft.options)
    ), SCHEMA, expected=expected)
    if not check.valid:
        return technical(check.reason)
    if draft.status in ("unsupported", "clarification_required"):
        return Reply(status=draft.status, reason="no_options")
    return submit_review(data.question, draft)
