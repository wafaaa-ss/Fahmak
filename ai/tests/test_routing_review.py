"""Review provenance and version isolation."""
import json
from collections import Counter

import pytest

from scripts import process_routing_review as review
from scripts import evaluate_routing as ev


@pytest.fixture
def inputs():
    return (ev.cases(), review.workbook("routing_review.xlsx"),
            review.workbook("routing_review_ai_assisted.xlsx"))


def test_only_human_correction_applied(inputs):
    revised, audit = review.reconcile(*inputs)
    assert revised == ev.cases(ev.REVISED)
    assert Counter(r["review_status"] for r in revised) == {"pending": 99, "human_confirmed": 1}
    changes = [(old, new) for old, new in zip(inputs[0], revised) if old != new]
    (old, new), = changes
    assert old["id"] == "B-060"
    assert new == dict(old, category="clear", expected_intents='["GENERAL_NEEDS"]',
                       expected_route="confirmed_single", review_status="human_confirmed")
    assert [a["id"] for a in audit if a["applied"]] == ["B-060"]
    assert Counter(a["recommendation"] for a in audit) == dict(approved=97, correct=2, discuss=1)


def test_proposals_are_separate(inputs):
    rows = ev.read_csv(review.PROPOSALS)[0]
    order, wording = rows
    assert [r["id"] for r in rows] == ["B-030", "B-074"]
    assert all(r["review_status"] == "pending" and r["applied"] == "False" for r in rows)
    assert json.loads(order["proposed_expected_intents"]) == json.loads(order["original_expected_intents"])[::-1]
    assert wording["proposed_text"] != wording["original_text"]


@pytest.mark.parametrize("key,index,value", [
    ("B-060", 12, None), ("B-030", 7, "approved"), ("B-074", 1, "changed"),
    ("B-001", 9, "FOOD_REQUEST"),
])
def test_reject_invalid_provenance(inputs, key, index, value):
    record = list(inputs[2][key])
    record[index] = value
    inputs[2][key] = tuple(record)
    with pytest.raises(ValueError):
        review.reconcile(*inputs)


def test_publish_preserves_existing_data(tmp_path):
    path = tmp_path / "sample.csv"
    review.publish(path, [{"id": "original"}])
    with pytest.raises(ValueError):
        review.publish(path, [{"id": "replacement"}])
    assert ev.read_csv(path)[0] == [{"id": "original"}]
