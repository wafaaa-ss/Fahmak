import pytest
from .audit import review,fixtures,screen,dump,index
from .evaluate import summarize,compound_metrics


def test_review_integrity():
    queue = review()
    assert len(queue)==99 and len({r["id"] for r in queue})==99
    assert all(r["review_status"]=="pending" and r["applied"]=="False" for r in queue)
    assert {r["id"] for r in queue if r["tier"]==1}>={"B-030","B-074"}


def test_reject_duplicate(tmp_path):
    f = tmp_path/"review.csv"
    f.write_text("id\na\na\n")
    with pytest.raises(ValueError):
        index(f,{"a"})


def test_overlap():
    with pytest.raises(ValueError):
        screen(["بِدّك شاي؟"],["بدك شاي"])
    dialect, compounds = fixtures()
    assert not screen([x[2] for x in dialect],[x["text"] for x in compounds])["flags"]


def test_exact_set_and_detection_differ():
    rows = [dict(labels="A B",compound=True,parts=["B","A"]),
            dict(labels="A B",compound=True,parts=["A","C"]),
            dict(labels="A",compound=False,ambiguous=True,intent="A")]
    m = compound_metrics(rows)
    assert m["f1"]==1 and m["compound_exact_rate"]==.5
    assert m["member_f1"]==.75 and m["all_exact"]==1


def test_missed_and_spurious():
    rows = [dict(labels="A B",compound=False,ambiguous=False,intent="A"),
            dict(labels="A",compound=True,parts=["A","C"])]
    m = compound_metrics(rows)
    assert m["fn"]==m["fp"]==1 and m["member_recall"]==.5


def test_confidence_denominators():
    s = summarize(["a","b","a"],["a","c","a"],[.4,.9,.75])
    assert s["high_wrong"]==s["low_correct"]==1
    assert s["selective"]["0.85"]["accuracy"]==0
    assert s["selective"]["0.95"]=={"n":0}
    assert s["balanced"]==.5 and s["per_class"]["b"]["recall"]==0


def test_no_overwrite(tmp_path):
    p = tmp_path/"frozen.json"
    dump(p,{"a":1})
    with pytest.raises(FileExistsError):
        dump(p,{})
