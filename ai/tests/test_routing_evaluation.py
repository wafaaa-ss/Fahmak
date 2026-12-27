"""Phase 17B scoring and safety checks, independent of model downloads."""
import pytest

from scripts import evaluate_routing as ev


def test_cohort_and_overlap():
    rows = ev.cases()
    audit = ev.overlap(rows)
    assert not audit["normalized_matches"] and not audit["near_ids"]
    assert sum(r["input_source"] == "asr" for r in rows) == 16


def test_denominators():
    sample = [
        ("clear", "confirmed_single", False),
        ("negated", "human_confirmation", True),
        ("compound", "compound", None),
        ("compound", "confirmed_single", None),
        ("ambiguous", "compound", None),
        ("unsupported", "clarification", True),
    ]
    rows = [dict(category=c, expected_route=ev.TARGETS[c], route=r, intent_correct=i,
                 requires_confirmation=True, allow_response_options=False) for c, r, i in sample]
    m = ev.metrics(rows)
    assert m["routing_accuracy"] == ev.ratio(2, 6)
    assert m["false_acceptance"] == ev.ratio(1, 4)
    assert m["compound_precision"] == m["compound_recall"] == ev.ratio(1, 2)
    assert m["correct_single_acceptance"] == ev.ratio(0, 2)
    assert m["single_acceptance"] == ev.ratio(1, 2)
    assert m["human_confirmation"] == m["clarification"] == ev.ratio(1, 6)
    assert m["raw_intent_accuracy"] == ev.ratio(2, 3)
    assert ev.metrics(rows[:1])["compound_precision"]["rate"] is None


@pytest.mark.parametrize("mode,expected", [
    ("no_verifier", "human_confirmation"),
    ("mock_oracle", "clarification"),
    ("mock_agree", "confirmed_single"),
])
def test_distinct_controls(monkeypatch, mode, expected):
    raw = dict(intent="FOOD_REQUEST", margin=4.0, route="classifier_candidate")
    monkeypatch.setattr("src.classification.intent_router.classify_question", lambda _: raw)
    row = dict(text="أيهم تقصد من بين الأشياء؟", input_source="text", category="ambiguous",
               expected_intents="[]", id="mock")
    result = ev.evaluate(row, mode, raw)
    assert result["route"] == expected
    assert not result["allow_response_options"] and result["requires_confirmation"]


@pytest.mark.parametrize("flag", ["allow_response_options", "requires_confirmation"])
def test_release_violation_aborts(monkeypatch, flag):
    outcome = dict(allow_response_options=False, requires_confirmation=True, reason="mock")
    outcome[flag] = not outcome[flag]
    monkeypatch.setattr(ev, "route_question", lambda *a, **k: outcome)
    with pytest.raises(RuntimeError, match="Safety"):
        ev.evaluate(ev.cases()[0], "no_verifier", {"margin": 1.0})
