"""Safety gate for advisory Phase 16 predictions. No response generation."""
import re
from inspect import getattr_static
from dataclasses import dataclass
from typing import Callable, Literal, Protocol, runtime_checkable

from ..preprocessing.text_normalizer import normalize_arabic
from .classifier import classify_question


@dataclass(frozen=True)
class Verdict:
    kind: Literal["single", "compound", "ambiguous", "unsupported"]
    intent: str | None = None


class SemanticVerifier(Protocol):
    def verify(self, question: str, candidate_intent: str) -> Verdict:
        """Assess the entire original question, including negation."""
        ...


@runtime_checkable
class IndependentVerifier(Protocol):
    def verify_independent(self, question: str) -> Verdict:
        """Assess the entire original question without seeing the prediction."""
        ...


# Conservative cues, not a complete Arabic parser. Repeated mentions of
# one topic and alternative answers alone do not imply multiple intents.
_TOPICS = tuple(map(re.compile, (
    r"وجع|ألم|المك|آلام",
    r"دوخ|دايخ|دوار",
    r"غثيان|استفر|تقيؤ",
    r"تنفس|نفَس|ضيق نفس|نفسك ضايق",
    r"تشرب|عطشان|ماء|\bمي\b",
    r"تاكل|تأكل|جوعان|طعام|تتعش",
    r"تنام|نعسان|تغف",
    r"حمام|مرحاض",
    r"وضعيت|تقلب|تتقلب",
)))
_LINK = re.compile(r"(?:\sو|\sأو\s|\sاو\s|[،,؛]|\sثم\s)")
_AMBIGUOUS = re.compile(
    r"(?:(?:طيب|و)\s*)?(?:وين|أين|شو|كيف|قديش|متى|هيك|هذا|هاي|إيش)"
    r"(?:\s+(?:هسا|يعني|بالضبط|بالزبط|هيك|هو|هي|كمان))?"
)


def _text_guard(text):
    if re.search(r"[؟?]\s*[^\W\d_]", text):
        return "compound", "multiple_questions"
    if _LINK.search(text):
        topics = sum(bool(pattern.search(text)) for pattern in _TOPICS)
        if topics >= 2 or re.search(r"\b(?:وين|أين)\b.*\sو\s*(?:قديش|كم|متى)", text):
            return "compound", "multiple_topic_cues"
    if _AMBIGUOUS.fullmatch(text.strip(" ؟?!،.")):
        return "clarification", "ambiguous_fragment"
    return None


def route_question(question: object, *, source: Literal["text", "asr"] = "text",
                   asr_certain: bool | None = None,
                   verifier: SemanticVerifier | IndependentVerifier | None = None,
                   classifier: Callable[[str], dict] | None = None) -> dict:
    """Only explicit semantic agreement can confirm a single intent.

    ASR callers must identify the source and supply a separate quality signal.
    No outcome authorizes automatic release of patient response options.
    """
    text = normalize_arabic(question)
    result = dict(question=question if isinstance(question, str) else "",
                  candidate_intent=None, margin=None, requires_confirmation=True,
                  allow_response_options=False)

    def finish(route, reason, status="not_attempted"):
        return dict(result, route=route, reason=reason, verification_status=status)

    if not any(ch.isalpha() for ch in text):
        return finish("clarification", "invalid_input")
    if source not in ("text", "asr"):
        return finish("clarification", "invalid_source")
    if (source == "asr" or asr_certain is not None) and asr_certain is not True:
        return finish("clarification", "asr_uncertain")
    guard = _text_guard(text)
    if guard:
        return finish(*guard)

    prediction = (classify_question if classifier is None else classifier)(question)
    candidate = prediction["intent"]
    result.update(candidate_intent=candidate, margin=prediction["margin"])
    other = candidate == "OTHER"
    deferred = prediction["route"] == "clarification_or_llm" and (
        prediction["reason"] == ("other_intent" if other else "low_margin")
    )
    if not candidate or (not deferred and prediction["route"] != "classifier_candidate"):
        return finish("clarification", prediction["reason"])

    try:
        # Python 3.11 runtime protocols can trigger dynamic __getattr__.
        # Require a declared method before dispatching a deferred candidate.
        if getattr_static(verifier, "verify_independent", None) is not None:
            verdict = verifier.verify_independent(question)
        elif other:
            return finish("unsupported", "other_candidate", "unverified")
        elif deferred:
            return finish("clarification", prediction["reason"])
        elif verifier is None:
            return finish("human_confirmation", "verifier_unavailable", "unavailable")
        else:
            verdict = verifier.verify(question, candidate)
    except Exception:
        return finish("clarification", "verifier_failed", "failed")
    if type(verdict) is Verdict and type(verdict.kind) is str:
        if verdict.kind == "single" and type(verdict.intent) is str and verdict.intent.strip():
            if verdict.intent == candidate:
                if other:
                    return finish("unsupported", "semantic_agreement", "deferred")
                return finish("confirmed_single", "semantic_agreement", "verified")
            return finish("clarification", "verifier_disagreement", "disagreed")
        if verdict.intent is None and verdict.kind in ("compound", "ambiguous", "unsupported"):
            route = "clarification" if verdict.kind == "ambiguous" else verdict.kind
            return finish(route, "verifier_" + verdict.kind, "deferred")
    return finish("clarification", "invalid_verdict", "failed")
