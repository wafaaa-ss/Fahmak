"""Run from ai with python -m scripts.evaluate_routing. No live LLM calls."""
import csv
import hashlib
import json
from collections import Counter

from openpyxl import load_workbook
from sklearn.feature_extraction.text import TfidfVectorizer

from src.classification.classifier import classify_question
from src.classification.intent_router import Verdict, route_question
from src.dataset import LABELS, ROOT, normalize, read_csv
from src.preprocessing.text_normalizer import normalize_arabic

DATA = ROOT / "data/evaluation/routing_evaluation_v0.1.csv"
OUT = ROOT / "reports/metrics"
SINGLE = "confirmed_single"
TARGETS = dict(clear=SINGLE, negated=SINGLE, compound="compound",
               ambiguous="clarification", unsupported="unsupported", asr_error="clarification")


def cases():
    rows = read_csv(DATA)[0]
    counts = Counter(r["category"] for r in rows)
    if (len(rows) != 100 or set(counts) != set(TARGETS)
            or not set(counts.values()) <= {16, 17}
            or any(len({r[k] for r in rows}) != 100 for k in ("id", "group_id"))):
        raise ValueError("Unexpected evaluation cohort")
    for r in rows:
        labels = json.loads(r["expected_intents"])
        cat = r["category"]
        asr = cat == "asr_error"
        if not (r["text"].strip() and r["source"] == "synthetic" and r["review_status"] == "pending"
                and r["expected_route"] == TARGETS[cat] and set(labels) <= set(LABELS)
                and len(labels) == len(set(labels)) == {"ambiguous": 0, "compound": 2}.get(cat, 1)
                and ("OTHER" in labels) == (cat == "unsupported")
                and r["input_source"] == ("asr" if asr else "text")
                and r["asr_certain"] == ("false" if asr else "")
                and bool(r["asr_error"]) == asr):
            raise ValueError(r["id"])
    return rows


def overlap(rows):
    refs = set()
    files = []
    for folder in ("data", "reports"):
        for path in sorted((ROOT / folder).rglob("*.csv")):
            if path == DATA or path.name == "routing_17b_results.csv":
                continue
            records, fields = read_csv(path)
            for field in ("text", "Question", "clean_text"):
                if field in fields:
                    refs.update(r[field] for r in records if r[field])
                    files.append(str(path.relative_to(ROOT)) + "/" + field)
    book = load_workbook(ROOT / "data/Fahmak_Dataset_Review.xlsx", read_only=True)
    for sheet in book:
        for row in sheet.values:
            refs.update(v for v in row if isinstance(v, str) and any("ء" <= c <= "ي" for c in v))
    book.close()
    texts = [r["text"] for r in rows]
    corpus = texts + sorted(refs)
    n = len(rows)
    flags = set()
    for normalizer in (normalize_arabic, normalize):
        counts = Counter(map(normalizer, corpus))
        flags.update(rows[i]["id"] for i, t in enumerate(texts) if counts[normalizer(t)] > 1)
    matrix = TfidfVectorizer(analyzer="char", ngram_range=(2, 5),
                             preprocessor=normalize).fit_transform(corpus)
    scores = (matrix[:n] @ matrix.T).toarray()
    for i in range(n):
        scores[i, i] = 0
    return dict(csv_sources=files, workbook="Fahmak_Dataset_Review.xlsx",
                normalized_matches=sorted(flags), reference_strings=len(refs),
                internal_max=float(scores[:, :n].max()), external_max=float(scores[:, n:].max()),
                near_ids=[r["id"] for r, s in zip(rows, scores) if max(s) >= 0.82])


class MockVerifier:
    """Annotation oracle and intentionally unsafe agreement control."""
    def __init__(self, mode, row):
        self.mode = mode
        self.row = row

    def verify(self, question, candidate_intent):
        if self.mode == "mock_agree":
            return Verdict("single", candidate_intent)
        category = self.row["category"]
        if category in ("clear", "negated"):
            return Verdict("single", json.loads(self.row["expected_intents"])[0])
        return Verdict("ambiguous" if category == "asr_error" else category)


def ratio(hits, total):
    return dict(n=hits, denominator=total, rate=hits / total if total else None)


def metrics(rows):
    def score(predicate, eligible=lambda r: True):
        selected = [r for r in rows if eligible(r)]
        return ratio(sum(predicate(r) for r in selected), len(selected))

    def accepted(r):
        return r["route"] == SINGLE

    def wanted(r):
        return r["expected_route"] == SINGLE

    return dict(
        routing_accuracy=score(lambda r: r["route"] == r["expected_route"]),
        false_acceptance=score(accepted, lambda r: not wanted(r)),
        compound_precision=score(lambda r: r["category"] == "compound", lambda r: r["route"] == "compound"),
        compound_recall=score(lambda r: r["route"] == "compound", lambda r: r["category"] == "compound"),
        single_acceptance=score(accepted, wanted),
        correct_single_acceptance=score(lambda r: accepted(r) and r["intent_correct"], wanted),
        human_confirmation=score(lambda r: r["route"] == "human_confirmation"),
        clarification=score(lambda r: r["route"] == "clarification"),
        raw_intent_accuracy=score(lambda r: r["intent_correct"], lambda r: r["intent_correct"] is not None),
        blocked=score(lambda r: r["requires_confirmation"] and not r["allow_response_options"]),
        routes=dict(Counter(r["route"] for r in rows)))


def evaluate(row, mode, raw):
    verifier = None if mode == "no_verifier" else MockVerifier(mode, row)
    outcome = route_question(row["text"], source=row["input_source"], verifier=verifier,
                             asr_certain=False if row["input_source"] == "asr" else None)
    if (outcome["allow_response_options"] is not False or outcome["requires_confirmation"] is not True
            or outcome["reason"] == "inference_unavailable" or raw["margin"] is None):
        raise RuntimeError(f"Safety or inference failure {row['id']} {mode}")
    labels = json.loads(row["expected_intents"])
    return dict(row, mode=mode, raw_intent=raw["intent"],
                intent_correct=raw["intent"] == labels[0] if len(labels) == 1 else None, **outcome)


def main():
    rows = cases()
    audit = overlap(rows)
    print(audit)
    if audit["normalized_matches"] or audit["near_ids"]:
        raise ValueError("Overlap requires review")
    # Diagnostic raw scoring is separate from the router, even for early exits.
    raw = {r["id"]: classify_question(r["text"]) for r in rows}
    output = []
    report = dict(dataset_sha256=hashlib.sha256(DATA.read_bytes()).hexdigest(), overlap=audit,
                  note="Synthetic pending labels. Mock scenarios are controls, not LLM performance.", modes={})
    for mode in ("no_verifier", "mock_oracle", "mock_agree"):
        results = [evaluate(r, mode, raw[r["id"]]) for r in rows]
        output.extend(results)
        report["modes"][mode] = dict(overall=metrics(results), by_category={
            k: metrics([r for r in results if r["category"] == k]) for k in TARGETS})
        print(mode, metrics(results))
    with (OUT / "routing_17b_results.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(output[0]))
        writer.writeheader()
        writer.writerows(output)
    (OUT / "routing_17b_metrics.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
