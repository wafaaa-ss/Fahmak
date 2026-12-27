"""Run from ai with python -m scripts.evaluate_classification_challenge."""
import csv
import json
from collections import Counter

from sklearn.feature_extraction.text import TfidfVectorizer

from src.classification.classifier import classify_question
from src.dataset import ROOT, normalize, read_csv, validate_challenge
from src.preprocessing.text_normalizer import normalize_arabic

OUT = ROOT / "reports/metrics"
DATA = ROOT / "data"
NEAR = 0.82


def training_rows():
    split, _ = read_csv(OUT / "dataset_split.csv")
    ids = {r["id"] for r in split if r["split"] == "train"}
    rows = []
    for name in ("Fahmak_200_cleaned", "Fahmak_expansion_train_candidates"):
        source, _ = read_csv(DATA / "processed" / (name + ".csv"))
        rows.extend(r for r in source if r["id"] in ids)
    if (len({r["id"] for r in split}) != len(split) or len(rows) != 485
            or {r["id"] for r in rows} != ids):
        raise ValueError("Unexpected training manifest or missing training IDs")
    return rows


def audit(questions, train):
    # Same character TF-IDF screen as Phase 1. No classifier fitting.
    matrix = TfidfVectorizer(analyzer="char", ngram_range=(2, 5),
                             preprocessor=normalize).fit_transform(
                                 r["text"] for r in questions + train)
    n = len(questions)
    scores = (matrix[:n] @ matrix[n:].T).toarray()
    for q, sim in zip(questions, scores):
        best = sim.argmax()
        exact = [r["id"] for r in train if normalize_arabic(r["text"]) == normalize_arabic(q["text"])]
        broad = [r["id"] for r in train if normalize(r["text"]) == normalize(q["text"])]
        near = [r["id"] for r, s in zip(train, sim) if s >= NEAR and r["id"] not in broad]
        q.update(exact_train_ids="|".join(exact), normalized_train_ids="|".join(broad),
                 near_train_ids="|".join(near), nearest_train_id=train[best]["id"],
                 nearest_similarity=float(sim[best]))


def score(row):
    pred = classify_question(row["text"])
    if pred["margin"] is None or not pred["requires_confirmation"]:
        raise RuntimeError(f"Invalid inference for {row['id']}: {pred['reason']}")
    labels = json.loads(row["expected_intents"])
    accepted = pred["route"] == "classifier_candidate"
    wanted = row["expected_route"] == "classifier"
    single = len(labels) == 1
    correct = pred["intent"] == labels[0] if single else None
    return dict(row, predicted_intent=pred["intent"], margin=pred["margin"],
                route=pred["route"], reason=pred["reason"], accepted=accepted,
                routing_correct=accepted == wanted, false_accept=accepted and not wanted,
                false_reject=wanted and not accepted, single_correct=correct,
                high_margin_error=single and not correct and pred["margin"] >= 0.09,
                compound_outside_labels=len(labels) > 1 and pred["intent"] not in labels)


def summarize(rows):
    def count(key):
        return sum(bool(r[key]) for r in rows)

    accepted = [r for r in rows if r["accepted"] and r["single_correct"] is not None]
    hits = sum(r["single_correct"] for r in accepted)
    return dict(total=len(rows), accepted=count("accepted"), fallback=len(rows)-count("accepted"),
                routing_correct=count("routing_correct"), routing_accuracy=count("routing_correct")/len(rows),
                incorrectly_accepted=count("false_accept"), incorrectly_rejected=count("false_reject"),
                high_margin_errors=count("high_margin_error"),
                accepted_single_total=len(accepted), accepted_single_correct=hits,
                accepted_single_accuracy=hits/len(accepted) if accepted else None,
                accepted_compound_outside_labels=sum(r["accepted"] and r["compound_outside_labels"] for r in rows))


def main():
    questions, _ = read_csv(DATA / "evaluation/challenge_questions_v0.1.csv")
    check = validate_challenge(questions, [])
    if not check["valid"]:
        raise ValueError(check["errors"])
    train = training_rows()
    audit(questions, train)
    rows = [score(q) for q in questions]
    flags = ("exact_train_ids", "normalized_train_ids", "near_train_ids",
             "false_accept", "false_reject", "high_margin_error")
    metrics = dict(
        dataset="challenge_questions_v0.1.csv", margin_threshold=0.09, training_rows=len(train),
        limitations="Synthetic pending annotations and proposed routes. ASR simulated. No clinical validation.",
        routing="classifier vs pooled llm/clarification. No specific fallback selection assessed.",
        labels="Single labels include OTHER and simulated ASR. High margin >= 0.09 includes diverted OTHER. Compound and ambiguous excluded from exact intent scoring.",
        overlap="Training normalization and broader Phase 1 normalization. Non-exact char 2-5 TF-IDF cosine >= 0.82 on joint corpus. Lexical screen cannot exclude semantic leakage.",
        exclusions=[], overall=summarize(rows),
        expected_routes=dict(Counter(r["expected_route"] for r in rows)),
        by_category={k: summarize([r for r in rows if r["challenge_type"] == k])
                     for k in check["distribution"]},
        flagged_ids={k: [r["id"] for r in rows if r[k]] for k in flags})
    clean = [r for r in rows if not any(r[k] for k in flags[:3])]
    metrics["excluding_overlap_flags"] = summarize(clean) if clean else None
    with (OUT / "classification_challenge_results.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (OUT / "classification_challenge_metrics.json").write_text(
        json.dumps(metrics, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(metrics["overall"], metrics["by_category"])


if __name__ == "__main__":
    main()

