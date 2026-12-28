"""Backend-compatible classifier dispatch through the Phase 8 safety gates."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from src.classification import intent_router as router

QUESTION = "  مِش عطشان هسا؟ "
WATER = "WATER_REQUEST"
PAIN = "PAIN_LOCATION"
NORMAL = dict(intent=WATER, margin=0.7, route="classifier_candidate", reason="threshold_met")
LOW = dict(intent=PAIN, margin=0.046988, route="clarification_or_llm", reason="low_margin")
OTHER = dict(intent="OTHER", margin=0.2, route="clarification_or_llm", reason="other_intent")


def check_result(out, question, route, status):
    assert out["question"] == question
    assert (out["route"], out["verification_status"]) == (route, status)
    assert out["requires_confirmation"] is True
    assert out["allow_response_options"] is False


@pytest.mark.parametrize("kwargs", [{}, {"classifier": None}])
def test_default_dispatch(monkeypatch, kwargs):
    default = Mock(return_value=NORMAL)
    monkeypatch.setattr(router, "classify_question", default)
    out = router.route_question(QUESTION, **kwargs)
    default.assert_called_once_with(QUESTION)
    assert out["candidate_intent"] == WATER
    check_result(out, QUESTION, "human_confirmation", "unavailable")


@pytest.mark.parametrize("prediction,independent,answer,route,status", [
    (LOW, True, PAIN, "confirmed_single", "verified"),
    (LOW, True, WATER, "clarification", "disagreed"),
    (OTHER, True, "OTHER", "unsupported", "deferred"),
    (OTHER, True, "GENERAL_NEEDS", "clarification", "disagreed"),
    (NORMAL, False, WATER, "confirmed_single", "verified"),
    (LOW, False, None, "clarification", "not_attempted"),
    (OTHER, False, None, "unsupported", "unverified"),
])
def test_injected_dispatch(monkeypatch, prediction, independent, answer, route, status):
    question = "وين بتحس بوجع؟" if prediction == LOW else QUESTION
    default = Mock(side_effect=AssertionError("Unexpected default classifier call"))
    monkeypatch.setattr(router, "classify_question", default)
    injected = Mock(return_value=prediction)
    verify = Mock(return_value=router.Verdict("single", answer))
    verifier = (SimpleNamespace(verify_independent=verify) if independent
                else SimpleNamespace(verify=verify))

    out = router.route_question(question, source="text", asr_certain=None,
                                verifier=verifier, classifier=injected)

    default.assert_not_called()
    injected.assert_called_once_with(question)
    if independent:
        verify.assert_called_once_with(question)
    elif answer is None:
        verify.assert_not_called()
    else:
        verify.assert_called_once_with(question, prediction["intent"])
    assert out["candidate_intent"] == prediction["intent"]
    assert out["margin"] == prediction["margin"]
    check_result(out, question, route, status)


@pytest.mark.parametrize("question,kwargs,route", [
    (QUESTION, {"source": "asr", "asr_certain": False}, "clarification"),
    ("وين؟", {}, "clarification"),
    ("بدك تشرب؟ بدك تاكل؟", {}, "compound"),
])
def test_guard_before_dispatch(question, kwargs, route):
    injected = Mock()
    out = router.route_question(question, classifier=injected, **kwargs)
    injected.assert_not_called()
    check_result(out, question, route, "not_attempted")
