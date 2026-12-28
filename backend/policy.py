"""Narrow synthetic demonstration policy. Nothing here grants LLM display permission."""
import json
import re
import os
from threading import Lock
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


# Canonical response sets. Only full questions can select one.
LIBRARY = {
    "بدك تشرب مي؟": ("WATER_REQUEST", "single_choice", ("بدي أشرب مي", "ما بدي أشرب مي")),
    "وين بتحس بوجع؟": ("PAIN_LOCATION", "multiple_choice",
                       ("براسي", "ببطني", "بظهري", "بمكان تاني")),
}
# Closed polar forms only. Use existing taxonomy labels, never insert user text.
POLAR = ("نعم", "لا", "لا أعرف", "لا أستطيع الإجابة", "إجابة أخرى")
WANT = r"(?:بدك|بتحب|بتحبي|حابب|حابة)"
FORMS = (
    (rf"{WANT} (?:تشرب(?:ي)? )?(?:مي|مية|ماء)", LIBRARY["بدك تشرب مي؟"]),
    (r"وين (?:(?:حاسس(?:ة)?|حاسة|بتحس(?:ي)?) ب(?:ال)?(?:وجع|ألم)|"
     r"(?:مكان )?(?:الوجع|الألم)|بوجعك|بتتوجع(?:ي)?)",
     LIBRARY["وين بتحس بوجع؟"]),
    (r"(?:(?:في )?عندك (?:وجع|ألم)|بتتوجع(?:ي)?|(?:حاسس(?:ة)?|حاسة) ب(?:وجع|ألم))",
     ("PAIN_PRESENCE", "single_choice", POLAR)),
    (rf"{WANT} تنام(?:ي)?", ("SLEEP_REQUEST", "single_choice",
                             POLAR[:2] + ("لاحقًا",) + POLAR[2:])),
    (r"(?:بردان(?:ة)?|حران(?:ة)?|(?:حاسس(?:ة)?|حاسة) ب(?:ال)?(?:برد|حر))",
     ("TEMPERATURE_FEELING", "single_choice",
      ("برد", "حر", "مناسب") + POLAR[2:])),
)


THERMAL = re.compile(
    r"(?:هل )?(?:(?:حاسس(?:ة)?|حاسة) |بتحس(?:ي)? )?ب?(?:ال)?(برد|حر) "
    r"(?:ولا|أو|او) ب?(?:ال)?(برد|حر) ?[؟?.]?"
)
OPEN_NEEDS = re.compile(
    r"(?:(?:شو|إيش|ايش) (?:بدك|محتاج(?:ة)?|بتحتاج(?:ي)?)|(?:كيف|بشو) (?:بقدر )?أساعدك)"
    r"(?: هسا| هلأ)? ?[؟?.]?"
)


def library_entry(q):
    match = THERMAL.fullmatch(q)
    if match and match[1] != match[2]:
        return ("TEMPERATURE_FEELING", "single_choice", match.groups())
    for pattern, entry in FORMS:
        if re.fullmatch(r"(?:هل )?" + pattern + r" ?[؟?.]?", q):
            return entry


# Closed grammar for a single water preference. No arbitrary slot text.
WATER_CHOICE = re.compile(
    r"(?:بدك|بتحب|بتفضل) (مي|مية|ماء) (باردة|عادية|فاترة) "
    r"(?:ولا|أو) (?:\1 )?(باردة|عادية|فاترة)[؟?]?"
)


# A single communicative act, with no free-form suffix or user-provided intent.
# Polar and exclusive forms use single choice. The reviewer checks meaning,
# speaker perspective and alternatives, not just the schema.
DYNAMIC_FORMS = (
    ("GENERAL_NEEDS", rf"(?:{WANT}|محتاج(?:ة)?) (?:مساعدة|حدا يساعدك)|{WANT} أساعدك"),
    ("COMFORT_CHECK", r"(?:مرتاح(?:ة)?|(?:حاسس(?:ة)?|حاسة) بالراحة)(?: بهالوضعية| بالسرير)?"),
    ("SLEEP_REQUEST", rf"{WANT} (?:تغفى|تاخد غفوة|تكمل(?:ي)? نوم)"),
    ("FOOD_REQUEST", rf"{WANT} (?:تاكل(?:ي)?|تتعشى|تفطر(?:ي)?|تتغدى)"),
    ("TOILET_REQUEST", rf"{WANT} (?:مساعدة ل)?(?:تروح(?:ي)? (?:عالحمام|على الحمام)|الحمام)"),
    ("POSITION_CHANGE", rf"{WANT} (?:نغير وضعيتك|أرفع راس السرير|تغير(?:ي)? وضعيتك)"),
    ("CONTACT_FAMILY", rf"{WANT} (?:أحكي مع |أتصل ب|نحكي مع )(?:أهلك|أخوك|أختك|أمك|أبوك)"),
    ("PAIN_INTENSITY", r"قديش (?:(?:قوة|شدة) (?:الوجع|الألم)|(?:الوجع|الألم) قوي)"),
    ("DIZZINESS_PRESENCE", r"(?:عندك |(?:حاسس(?:ة)?|حاسة) ب)دوخة"),
    ("NAUSEA_PRESENCE", r"(?:عندك |(?:حاسس(?:ة)?|حاسة) ب)غثيان"),
)


def dynamic_intent(q):
    if OPEN_NEEDS.fullmatch(q):
        return "GENERAL_NEEDS"
    match = WATER_CHOICE.fullmatch(q)
    if match and match[2] != match[3]:
        return "WATER_REQUEST"
    for intent, pattern in DYNAMIC_FORMS:
        if re.fullmatch(r"(?:هل )?(?:" + pattern + r")(?: هسا| هلأ)? ?[؟?.]?", q):
            return intent


def verified_intent(q):
    if entry := library_entry(q):
        return entry[0]
    return dynamic_intent(q)


# Single-process demo. Reserve before transport, including timeouts and failures.
_budget = os.getenv("FAHMAK_AZURE_REQUEST_LIMIT", "0")
remaining = int(_budget) if re.fullmatch("[0-9]{1,6}", _budget) else 0
_budget_lock = Lock()


def reserve_request():
    global remaining
    with _budget_lock:
        if remaining <= 0:
            return False
        remaining -= 1
        return True


class ScopeVerifier:
    """Question-only library and closed grammar. Abstain outside this scope."""

    def verify_independent(self, question: str) -> Verdict:
        expected = verified_intent(normalize_arabic(question))
        if expected:
            return Verdict("single", expected)
        # Clear topics with no safe equivalent in the supported answer sets.
        if re.fullmatch(
            rf"(?:تعبان(?:ة)?|عطشان(?:ة)?|(?:حاسس(?:ة)?|حاسة) ب(?:ال)?(?:تعب|عطش)|"
            rf"{WANT} ترتاح(?:ي)?|شو (?:الدوا|الدواء) المناسب) ?[؟?.]?",
            normalize_arabic(question),
        ):
            return Verdict("unsupported")
        return Verdict("ambiguous")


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
    if entry := library_entry(q):
        _, kind, labels = entry
        payload = dict(status="success", response_type=kind, options=list(labels))
        if not SCHEMA.is_valid(payload):
            return technical("library_invalid")
        return Reply(**payload, allow_response_options=True, reason="demo_library")
    if dynamic_intent(q) != expected_intent:
        return Reply(status="unsupported", reason="outside_scope", failure_stage="eligibility")
    if fixtures or not review_enabled or submit_review is None:
        return Reply(status="review_required", reason="generation_disabled", failure_stage="eligibility")
    if not reserve_request():
        return Reply(status="review_required", reason="budget_exhausted", failure_stage="eligibility")
    # Simultaneous needs are compatible. A reviewer must still check every
    # proposed combination. Never reinterpret exclusive questions as multi.
    kind = "multiple_choice" if OPEN_NEEDS.fullmatch(q) else "single_choice"
    expected = TrustedExpectations(data.question, kind)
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
