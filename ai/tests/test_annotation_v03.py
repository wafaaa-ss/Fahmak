"""Regression contract for the explicit user reversal, independent of model fitting."""
from collections import Counter
import json
from scripts import evaluate_routing as ev
from scripts.reconcile_v03 import KEY, OUT, QUESTION, digest, load, one, revision
from src.dataset import read_csv


def test_annotation_delta():
    rows, event = revision()
    assert rows == ev.cases(ev.CURRENT)
    assert Counter(r["review_status"] for r in rows) == {"pending":99,"human_confirmed":1}
    old = ev.cases(ev.REVISED)
    assert [a["id"] for a,b in zip(old,rows,strict=True) if a!=b]==[KEY]
    a,b = one(old),one(rows)
    assert {k for k in a if a[k]!=b[k]}=={"category","expected_intents","expected_route"}
    assert a["text"] == b["text"] == QUESTION
    assert json.loads(a["expected_intents"])==["GENERAL_NEEDS"]
    assert json.loads(b["expected_intents"])==["OTHER"]
    assert b["expected_route"]==b["category"]=="unsupported"
    assert b["review_status"]=="human_confirmed"
    assert load(OUT/"decision.json")==dict(event,dataset_sha256=digest(ev.CURRENT))


def test_revised_predictions_and_routes():
    results = read_csv(OUT/"baseline_results.csv")[0]
    assert len(results)==300
    for mode,metrics in load(OUT/"baseline_metrics.json")["modes"].items():
        row = one([r for r in results if r["mode"]==mode])
        assert row["raw_intent"]=="OTHER" and row["intent_correct"]=="True"
        assert row["route"]==row["expected_route"]=="unsupported"
        assert metrics["overall"]["raw_intent_accuracy"]==ev.ratio(50,66)
    models = read_csv(OUT/"comparison.csv")[0]
    assert len(models)==11
    for m in models:
        report = load(OUT/(m["model"]+".json"))
        confirmed = one(report["confirmed_only"])
        assert confirmed["correct"] and confirmed["expected"]==[confirmed["prediction"]]==["OTHER"]
        assert report["report"]["OTHER"]["support"]==17
        assert report["report"]["GENERAL_NEEDS"]["support"]==1
    assert load(OUT/"semantic-char.json")["accuracy"]==56/66


def test_no_stale_error_flag():
    r = one(read_csv(OUT/"phase17e_review.csv")[0])
    assert r["prediction"]=="OTHER" and "incorrect" not in r["flags"]
    assert load(OUT/"phase17e_analysis.json")["routing"]["experimental"]["correct"]==53
    assert load(OUT/"phase17f_prior.json")["high_wrong"]==0
