from pathlib import Path
from zipfile import ZipFile
import json

import joblib
import numpy as np
import pytest

from src.dataset import ROOT
from src.classification.classifier import MODEL_PATH
from .audit import audit, LOCAL
from .model import Candidate, Encoder, clean, settings
from .metrics import classification, routing
from .policy import simulate, clauses


@pytest.mark.parametrize("value", [None, 3, "", " ", "ا"*2049])
def test_invalid(value):
    with pytest.raises(ValueError):
        clean(value, "fold")


def test_normalization():
    assert clean("  أَلـم؟  WATER", "fold") == "الم WATER"
    assert clean("على", "fold") == "علي"
    assert clean("بددددي", "fold") == "بددي"
    assert clean("ألم؟", "v1") == "ألم؟"
    assert clean("لا أريد", "fold").startswith("لا ")
    with pytest.raises(ValueError):
        clean("ألم", "unknown")


def test_fit_temperature_and_reload(tmp_path):
    cfg = settings()
    m = Candidate(cfg["models"][3], cfg["seed"])
    encoder = Encoder()
    data = [dict(text=t, intent=str(i)) for i, t in enumerate(["بدي مي", "وين الوجع", "بدك تنام"])]
    m.fit(data, encoder)
    m.calibrate(data, encoder)
    path = tmp_path / "model.joblib"
    joblib.dump(m, path)
    m = joblib.load(path)
    p = m.probabilities(m.scores(["بدي مي", " بدي  مي؟ "], encoder))
    np.testing.assert_allclose(p[0], p[1])
    np.testing.assert_allclose(p.sum(axis=1), 1)
    assert m.temperature > 0


def test_compounds():
    assert clauses("بدك تشرب وبدك تنام؟") == ["بدك تشرب", "بدك تنام"]
    assert clauses("وين الوجع؟") == ["وين الوجع"]
    row = dict(text="بدك مساعدة وبدك تنام", input_source="text")
    for labels, expected in [({"A", "B"}, "compound"), ({"A"}, "human_confirmation")]:
        outcome = simulate(row, "A", 1., .9, labels, None, "segments", settings())
        assert outcome["route"] == expected
        assert outcome["requires_confirmation"] and not outcome["allow_response_options"]


@pytest.mark.parametrize("source", ["asr", "invalid"])
def test_source_guard(source):
    r = simulate(dict(text="كيف؟ وين؟", input_source=source), "A", 1., 1.,
                 {"A", "B"}, None, "segments", settings())
    assert r["route"] == "clarification"


def test_other_never_overridden():
    class Check:
        def rank(self, text):
            return "GENERAL_NEEDS", .5
    row = dict(text="بدك مساعدة", input_source="text")
    for evidence in [None, Check()]:
        r = simulate(row, "OTHER", 1., .95, set(), evidence, "verify-other", settings())
        assert r["checked"] and r["route"] == "clarification"
    for gap, p in [(.001, .99), (1., .1)]:
        assert simulate(row, "A", gap, p, set(), None, "confidence", settings())["route"] == "clarification"


def test_metrics():
    c = classification(np.array(["a","b"]), np.array([[.8,.2],[.1,.9]]), np.array(["a","b"]))
    assert c["ece"] == pytest.approx(.15)
    assert c["brier"] == pytest.approx(.05)
    with pytest.raises(RuntimeError):
        routing([{}], [dict(allow_response_options=True)], [], [])


def test_audit(tmp_path):
    train, val, rows = audit(tmp_path)
    assert len(train) == 485 and len(val) == 30 and len(rows) == 100
    assert not {r["group_id"] for r in train} & {r["group_id"] for r in val + rows}


def test_future_review(tmp_path):
    from src.dataset import read_csv, write_csv
    from scripts.evaluate_routing import REVISED
    rows, columns = read_csv(REVISED)
    rows[0]["review_status"] = "human_confirmed"
    path = tmp_path / "fixture.csv"
    write_csv(path, rows, columns)
    assert audit(tmp_path, path)[2][0]["review_status"] == "human_confirmed"


def test_overlap_rejected(tmp_path):
    from src.dataset import read_csv, write_csv
    from scripts.evaluate_routing import REVISED
    rows, columns = read_csv(REVISED)
    rows[0]["text"] = read_csv(ROOT / "data/processed/Fahmak_200_cleaned.csv")[0][0]["text"]
    path = tmp_path / "overlap.csv"
    write_csv(path, rows, columns)
    with pytest.raises(ValueError, match="issues"):
        audit(tmp_path, path)


@pytest.mark.skipif(not (LOCAL / "baseline.zip").exists(), reason="local rollback archive required")
def test_rollback(tmp_path):
    with ZipFile(LOCAL / "baseline.zip") as archive:
        archive.extractall(tmp_path)
    for folder in ["src", "models", "config"]:
        for f in (ROOT / folder).rglob("*"):
            if f.suffix in (".py", ".joblib", ".json"):
                assert (tmp_path / f.relative_to(ROOT)).read_bytes() == f.read_bytes()
    restored = joblib.load(tmp_path / MODEL_PATH.relative_to(ROOT))
    assert restored.classes_.tolist() == json.loads((tmp_path / "config/intent_classifier_config.json").read_text())["classes"]
    np.testing.assert_array_equal(restored.decision_function(np.eye(1,768)),
                                  joblib.load(MODEL_PATH).decision_function(np.eye(1,768)))
