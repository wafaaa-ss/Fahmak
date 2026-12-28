"""Conservative draft checks. Passing means eligible for review, never safe to display."""
from dataclasses import dataclass
import unicodedata

from jsonschema import Draft202012Validator


# Preserve hamza, shadda (which can change the verb), negation and word boundaries.
_OPTIONAL = str.maketrans("", "", "\u0640\u064b\u064c\u064d\u064e\u064f\u0650\u0652")


def comparison_key(label: str) -> str:
    text = unicodedata.normalize("NFC", label).translate(_OPTIONAL)
    return " ".join(text.split())


@dataclass(frozen=True)
class TrustedExpectations:
    """Server-only metadata for one exact question. Labels are literal, not concepts."""
    question: str
    response_type: str | None = None
    required_labels: tuple[str, ...] = ()


@dataclass(frozen=True)
class Validation:
    valid: bool
    reason: str


def validate_response(
    question: str, payload: object, validator: Draft202012Validator,
    *, expected: TrustedExpectations | None = None,
) -> Validation:
    """Never modify the question or labels. Never infer alternatives from wording."""
    if not isinstance(question, str) or not question.strip():
        return Validation(False, "invalid_input")
    labels = payload.get("options") if isinstance(payload, dict) else None
    if isinstance(labels, list) and any(isinstance(s, str) and not comparison_key(s) for s in labels):
        return Validation(False, "empty_option")
    if not validator.is_valid(payload):
        return Validation(False, "invalid_schema")
    if payload["status"] != "success":
        return Validation(True, payload["status"])

    keys = {comparison_key(label) for label in labels}
    if len(keys) != len(labels):
        return Validation(False, "duplicate_options")
    if expected is not None:
        if expected.question != question:
            return Validation(False, "expectation_question_mismatch")
        if expected.response_type is not None and payload["response_type"] != expected.response_type:
            return Validation(False, "response_type_mismatch")
        if any(comparison_key(label) not in keys for label in expected.required_labels):
            return Validation(False, "missing_alternatives")
    return Validation(True, "requires_human_review")
