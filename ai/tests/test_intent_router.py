"""Offline policy tests. No real semantic verifier or downloaded weights."""
import json
from unittest.mock import Mock

import pytest

from src.classification import intent_router as router
from src.dataset import ROOT, read_csv

CASES = read_csv(ROOT / "data/evaluation/routing_development_v0.1.csv")[0]


@pytest.fixture
def classifier(monkeypatch):
    stub = Mock(return_value=dict(intent="WATER_REQUEST", margin=3.8,
                                 route="classifier_candidate", reason="threshold_met"))
    monkeypatch.setattr(router, "classify_question", stub)
    return stub


@pytest.mark.parametrize("row", CASES, ids=lambda r: r["id"])
def test_synthetic_contract(classifier, row):
    assert row["review_status"] == "unreviewed"
    candidate = row["mock_candidate"]
    classifier.return_value["intent"] = candidate
    kind = row["mock_verdict"]
    verifier = None if kind == "none" else Mock()
    if kind == "error":
        verifier.verify.side_effect = TimeoutError()
    elif kind == "single" or kind.isupper():
        verifier.verify.return_value = router.Verdict("single", candidate if kind == "single" else kind)
    elif verifier:
        verifier.verify.return_value = router.Verdict(kind)
    result = router.route_question(
        row["text"], source=row["source"], verifier=verifier,
        asr_certain={"true": True, "false": False, "": None}[row["asr_certain"]])
    assert result["route"] == row["expected_route"]
    assert result["requires_confirmation"] is True
    assert result["allow_response_options"] is False
    assert result["question"] == row["text"]
    assert (result["verification_status"] == "verified") == (result["route"] == "confirmed_single")
    if result["route"] == "confirmed_single":
        verifier.verify.assert_called_once_with(row["text"], candidate)
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("question", [None, {}, 42, "\t", "ـَ", "؟!", "123"])
def test_invalid_input(classifier, question):
    result = router.route_question(question)
    assert result["reason"] == "invalid_input"
    assert result["margin"] is None
    classifier.assert_not_called()


@pytest.mark.parametrize("signal", [False, None, 1, "true"])
def test_asr_requires_explicit_quality(classifier, signal):
    result = router.route_question("بدك تشرب؟", source="asr", asr_certain=signal)
    assert result["reason"] == "asr_uncertain"
    classifier.assert_not_called()


def test_high_margin_never_sufficient(classifier):
    q = "  مِش عطشان هسا؟ "
    assert router.route_question(q)["route"] == "human_confirmation"
    verifier = Mock()
    verifier.verify.return_value = router.Verdict("single", "FOOD_REQUEST")
    out = router.route_question(q, verifier=verifier)
    classifier.assert_called_with(q)
    verifier.verify.assert_called_once_with(q, "WATER_REQUEST")
    assert out["route"] == "clarification"
    assert out["verification_status"] == "disagreed"
    assert out["candidate_intent"] == "WATER_REQUEST"
    assert out["margin"] == 3.8
    assert not out["allow_response_options"]


@pytest.mark.parametrize("bad", [None, True, "yes", {}, router.Verdict("single"),
                                 router.Verdict("compound", "WATER_REQUEST")])
def test_invalid_verification(classifier, bad):
    verifier = Mock()
    verifier.verify.return_value = bad
    out = router.route_question("بدك تشرب؟", verifier=verifier)
    assert out["route"] == "clarification"
    assert out["verification_status"] == "failed"


@pytest.mark.parametrize("reason,intent,margin", [
    ("low_margin", "WATER_REQUEST", 0.089),
    ("inference_unavailable", None, None),
    ("other_intent", "OTHER", 2.1),
])
def test_no_override_of_phase16_deferral(classifier, reason, intent, margin):
    classifier.return_value.update(intent=intent, margin=margin, reason=reason,
                                   route="clarification_or_llm" if intent else "clarification")
    verifier = Mock()
    out = router.route_question("هل ترغب بماء بارد؟", verifier=verifier)
    assert out["route"] == ("unsupported" if intent == "OTHER" else "clarification")
    verifier.verify.assert_not_called()
