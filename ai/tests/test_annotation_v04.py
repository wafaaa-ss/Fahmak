"""V0.4 human review reconciliation and isolation checks."""
import json
from collections import Counter

import pytest
from scripts import evaluate_routing as ev
from scripts import reconcile_v04 as rev
from src.dataset import ROOT,read_csv


def test_export_and_provenance():
    rows = ev.cases(ev.REVIEWED)
    assert len(rows)==len({r["id"] for r in rows})==100
    summary = json.loads((rev.OUT/"summary.json").read_text())
    for name,checksum in summary["sha256"].items():
        assert rev.digest(ROOT/name)==checksum
    for group,n in (("approved",66),("ambiguous",17),("asr_pending",16)):
        subset = read_csv(rev.OUT/(group+".csv"))[0]
        assert len(subset)==n
        assert subset==[r for r in rows if r["evidence_status"]==group]
    assert Counter(r["review_status"] for r in rows)==dict(approved=66,needs_revision=33,human_confirmed=1)
    for a,b in zip(ev.cases(ev.CURRENT),rows,strict=True):
        assert all(a[k]==b[k] for k in a if k not in ("review_status","expected_intents"))
        if b["id"]=="B-060":
            assert b["review_status"]=="human_confirmed" and b["expected_intents"]=='["OTHER"]'
        else:
            assert b["reviewer"]=="team_reviewer_01" and b["review_date"]=="2026-12-28"
        if b["review_status"]=="needs_revision":
            assert b["expected_route"]=="clarification" and b["expected_intents"]=="[]"
            assert json.loads(b["probable_intents"])==json.loads(a["expected_intents"])
        else:
            assert b["probable_intents"]=="[]"
            assert set(json.loads(a["expected_intents"]))==set(json.loads(b["expected_intents"]))


def test_approved_corrections():
    rows = {r["id"]:r for r in ev.cases(ev.REVIEWED)}
    for k,labels in {"B-018":["PAIN_PRESENCE","DIZZINESS_PRESENCE"],
                     "B-021":["NAUSEA_PRESENCE","FOOD_REQUEST"],
                     "B-029":["DIZZINESS_PRESENCE","POSITION_CHANGE"],
                     "B-030":["EMOTIONAL_STATE","SLEEP_REQUEST"],
                     "B-082":["EMOTIONAL_STATE"]}.items():
        assert rows[k]["review_status"]=="approved"
        assert json.loads(rows[k]["expected_intents"])==labels


@pytest.mark.parametrize("key,field,value",[
    ("B-030",3,"SLEEP_REQUEST | EMOTIONAL_STATE"),
    ("B-036",3,"UNDERSTANDING"),("B-037",4,"clear"),
    ("B-085",5,"confirmed_single"),("B-100",6,"approved"),
    ("B-094",11,"verified"),("B-018",1,"edited"),("B-082",7,"")])
def test_rejects_drift(key,field,value):
    review = rev.review()
    review[key][rev.HEAD[field]]=value
    with pytest.raises(ValueError,match=key):
        rev.merge(ev.cases(ev.CURRENT),review)


def test_no_duplicate_ids_or_legacy_scoring():
    with pytest.raises(ValueError):
        rev.index([{"id":k} for k in rev.EXPECTED]+[{"id":"B-001"}])
    with pytest.raises(ValueError,match="denominators"):
        ev.run(ev.REVIEWED,"unused")
