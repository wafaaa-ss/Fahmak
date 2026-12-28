"""Independent verification of advisory predictions, without external services."""
import json
from unittest.mock import Mock

import pytest

from src.classification import classifier, intent_router as router

PAIN = "PAIN_LOCATION"
OTHER = "OTHER"
Verdict = router.Verdict


class Blind:
    def __init__(self, answer):
        self.verify_independent = Mock(return_value=answer)
        if isinstance(answer, Exception):
            self.verify_independent.side_effect = answer


@pytest.mark.parametrize("candidate", [PAIN, OTHER])
@pytest.mark.parametrize("answer,route,status", [
    ("agree", "confirmed_single", "verified"),
    (Verdict("single", "GENERAL_NEEDS"), "clarification", "disagreed"),
    (Verdict("ambiguous"), "clarification", "deferred"),
    (Verdict("compound"), "compound", "deferred"),
    (Verdict("unsupported"), "unsupported", "deferred"),
    (TimeoutError(), "clarification", "failed"),
    (Verdict("single"), "clarification", "failed"),
    ({"kind": "single"}, "clarification", "failed"),
    (None, "clarification", "not_attempted"),
])
def test_deferred(monkeypatch, candidate, answer, route, status):
    other = candidate == OTHER
    q = "  مِش بدك أقرّبلك التلفون؟ " if other else "وين بتحس بوجع؟"
    prediction = dict(intent=candidate, margin=0.18 if other else 0.046988,
                      route="clarification_or_llm", reason="other_intent" if other else "low_margin")
    monkeypatch.setattr(router, "classify_question", Mock(return_value=prediction))
    if answer == "agree":
        answer = Verdict("single", candidate)
        if other:
            route, status = "unsupported", "deferred"
    if answer is None and other:
        route, status = "unsupported", "unverified"
    verifier = Blind(answer) if answer is not None else None
    out = router.route_question(q, verifier=verifier)
    if verifier:
        verifier.verify_independent.assert_called_once_with(q)
    assert (out["route"], out["verification_status"]) == (route, status)
    assert out["question"] == q and out["candidate_intent"] == candidate
    assert out["requires_confirmation"] is True and out["allow_response_options"] is False


@pytest.mark.parametrize("q,kwargs,route", [
    ("وين؟", {}, "clarification"),
    ("بدك تشرب؟ بدك تاكل؟", {}, "compound"),
    ("وين بتحس بوجع؟", {"source": "asr"}, "clarification"),
])
def test_guards(q, kwargs, route):
    verifier = Blind(Verdict("single", PAIN))
    out = router.route_question(q, verifier=verifier, **kwargs)
    verifier.verify_independent.assert_not_called()
    assert out["route"] == route and not out["allow_response_options"]


def test_independent_verification_across_supported_vocabulary(monkeypatch):
    config = json.loads((classifier.CONFIG_DIR / "intent_classifier_config.json").read_text())
    q = "  مِش هيك قصدك؟ "
    for label in set(config["classes"]) - {OTHER}:
        prediction = dict(intent=label, margin=1.0, route="classifier_candidate",
                          reason="threshold_met")
        monkeypatch.setattr(router, "classify_question", Mock(return_value=prediction))
        verifier = Blind(Verdict("single", label))
        out = router.route_question(q, verifier=verifier)
        verifier.verify_independent.assert_called_once_with(q)
        assert out["route"] == "confirmed_single"
        assert out["requires_confirmation"] is True
        assert out["allow_response_options"] is False
