"""Run from ai with python -m phase17d.run [versioned routing CSV]."""
import json
import sys
import logging
import warnings
from datetime import datetime
from pathlib import Path
from time import perf_counter

import joblib
import numpy as np
from scipy.special import softmax
from scipy.stats import binomtest

from src.dataset import ROOT, read_csv, write_csv
from scripts.evaluate_routing import REVISED
from .audit import LOCAL, audit
from .metrics import classification, routing
from .model import Candidate, Encoder, settings
from .policy import Evidence, clauses, simulate

MODES = ("legacy", "segments", "verify-other", "confidence", "selective")
PAIRS = [
    ("بدك تشرب مي؟", "  بدك  تشرب مي! "),
    ("بدك مي؟", "هل تريد ماء؟"),
    ("عندك دوخة؟", "عندك دوخه؟"),
    ("كيف نفسيتك؟", "كيف نفسيتك اليوم؟"),
    ("بدك تنام هسا؟", "هسا بدك تنام؟"),
    ("بدك تشرب مي؟", "بدك تشرب water؟"),
    ("وين الألم؟", "وين الالم؟"),
]


def dump(path: Path, obj: object) -> None:
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf8")


def run(cohort: Path = REVISED) -> Path:
    cfg = settings()
    out = LOCAL / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    out.mkdir(parents=True)
    logging.info("output=%s", out)
    train, val, rows = audit(out, cohort)
    dump(out / "settings.json", cfg)
    texts = [r["text"] for r in rows]
    labels = [set(json.loads(r["expected_intents"])) for r in rows]
    singles = [i for i, ls in enumerate(labels) if len(ls) == 1]
    y = np.array([next(iter(labels[i])) for i in singles])
    verified = [i for i, r in enumerate(rows) if r["review_status"] == "human_confirmed"]
    fragments = [clauses(t) for t in texts]
    flat = list(dict.fromkeys(t for group in fragments if len(group) >= 2 for t in group))
    encoder = Encoder()
    evidence = Evidence(Encoder())
    summary, review, votes = [], [], [[] for _ in rows]
    audit_rows = read_csv(ROOT / "reports/metrics/routing_17c_review_audit.csv")[0]
    history = {r["id"]: r for r in audit_rows}
    for spec in cfg["models"]:
        m = Candidate(spec, cfg["seed"])
        logging.info("candidate=%s", m.name)
        start = perf_counter()
        m.fit(train, encoder)
        fit_s = perf_counter() - start
        m.calibrate(val, encoder)
        path = out / (m.name + ".joblib")
        joblib.dump(m, path)
        scores = m.scores(texts, Encoder())
        m = joblib.load(path)
        start = perf_counter()
        rerun = m.scores(texts, Encoder())
        ms = 1000 * (perf_counter() - start) / len(rows)
        np.testing.assert_allclose(scores, rerun, atol=1e-5)
        classes = m.model.classes_
        probs = m.probabilities(scores)
        order = np.argsort(-scores, axis=1, kind="stable")
        pred = classes[order[:, 0]]
        gaps = np.array([s[a] - s[b] for s, (a, b) in zip(scores, order[:, :2])])
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", message="y_pred contains classes not in y_true")
            result = classification(y, probs[singles], classes)
            raw = classification(y, softmax(scores[singles], axis=1), classes)
        ci = binomtest(int((pred[singles] == y).sum()), len(y)).proportion_ci()
        result.update(temperature=m.temperature, unscaled_ece=raw["ece"], unscaled_brier=raw["brier"],
                      nominal_interval=list(ci), fit_s=fit_s, batch_ms_per_row=ms, bytes=path.stat().st_size)
        start = perf_counter()
        frag_pred = dict(zip(flat, classes[m.scores(flat, Encoder()).argmax(axis=1)])) if flat else {}
        result["clause_batch_ms"] = 1000 * (perf_counter() - start)
        parts = [{frag_pred[t] for t in group} if len(group) >= 2 else set() for group in fragments]
        result["routes"] = {}
        confirmed = []
        for mode in MODES:
            evidence.encoder.cache.clear()
            start = perf_counter()
            outcomes = [simulate(r, pred[i], gaps[i], probs[i].max(), parts[i], evidence, mode, cfg)
                        for i, r in enumerate(rows)]
            stats = routing(rows, outcomes, parts, labels)
            stats["policy_ms_total"] = 1000 * (perf_counter() - start)
            stats["confirmed_annotation_hits"] = sum(outcomes[i]["route"] == rows[i]["expected_route"] for i in verified)
            result["routes"][mode] = stats
            if mode == "segments":
                segment_routes = outcomes
        variants = [t for pair in PAIRS for t in pair] + ["  " + t.rstrip("؟?!") + " ! " for t in texts]
        perturbed = classes[m.scores(variants, encoder).argmax(axis=1)]
        result["format_consistency"] = float((perturbed[-len(rows):] == pred).mean())
        result["pairs"] = [(*pair, *perturbed[i*2:i*2+2]) for i, pair in enumerate(PAIRS)]
        detail = []
        for i, r in enumerate(rows):
            votes[i].append(pred[i])
            item = dict(id=r["id"], prediction=pred[i], runner=classes[order[i, 1]],
                        third=classes[order[i, 2]], margin=float(gaps[i]), confidence=float(probs[i].max()),
                        segments=sorted(parts[i]), route=segment_routes[i]["route"])
            detail.append(item)
            if i in verified:
                confirmed.append(dict(**item, expected=sorted(labels[i]), expected_route=r["expected_route"]))
            elif m.name == "baseline":
                reasons = []
                if labels[i] and pred[i] not in labels[i]:
                    reasons.append("label disagreement")
                if r["category"] in ("ambiguous", "compound"):
                    reasons.append(r["category"])
                if gaps[i] < cfg["margin"]:
                    reasons.append("narrow margin")
                if segment_routes[i]["route"] != r["expected_route"]:
                    reasons.append("route mismatch")
                prior = history.get(r["id"], {})
                if prior.get("recommendation") not in ("approved", "approve", "Approve", None):
                    reasons.append(prior["recommendation"])
                review.append(dict(r, **item, reasons=reasons, previous=prior.get("rationale", ""),
                                   reviewer=prior.get("reviewer", ""), index=i))
        result.update(confirmed_only=confirmed, diagnostics=detail)
        dump(out / (m.name + ".json"), result)
        route = result["routes"]["segments"]
        summary.append(dict(name=m.name, accuracy=result["accuracy"], balanced=result["balanced"],
                            macro=result["report"]["macro avg"]["f1-score"],
                            weighted=result["report"]["weighted avg"]["f1-score"],
                            top2=result["top2"], ece=result["ece"], brier=result["brier"],
                            precision=route["precision"], recall=route["recall"], f1=route["f1"],
                            exact=route["exact_sets"], routing=route["accuracy"],
                            consistency=result["format_consistency"], ms=ms, bytes=result["bytes"]))
    for item in review:
        choices = votes[item.pop("index")]
        item["candidate_votes"] = " | ".join(sorted(set(choices)))
        if len(set(choices)) > 1:
            item["reasons"].append("candidate disagreement")
        item["priority"] = len(item["reasons"]) + 2 * ("label disagreement" in item["reasons"])
        item["reasons"] = ", ".join(item["reasons"]) or "pending independent review"
    if review:
        write_csv(out / "pending.csv", sorted(review, key=lambda r: -r["priority"]), list(review[0]))
    write_csv(out / "comparison.csv", summary, list(summary[0]))
    return out


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    print(run(Path(sys.argv[1]) if len(sys.argv) > 1 else REVISED))
