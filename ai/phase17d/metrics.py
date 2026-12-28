"""Fixed vocabulary, explicit denominators, multiclass Brier and top-label ECE."""
from collections import Counter
import numpy as np
from sklearn.metrics import classification_report, confusion_matrix, balanced_accuracy_score


def classification(y: np.ndarray, probs: np.ndarray, classes: np.ndarray) -> dict:
    order = np.argsort(-probs, axis=1, kind="stable")
    pred = classes[order[:, 0]]
    correct = y == pred
    conf = probs.max(axis=1)
    report = classification_report(y, pred, labels=classes, output_dict=True, zero_division=0)
    bins = []
    for i in range(10):
        mask = np.minimum((conf * 10).astype(int), 9) == i
        if mask.any():
            bins.append(dict(lower=i / 10, n=int(mask.sum()), confidence=float(conf[mask].mean()),
                             accuracy=float(correct[mask].mean())))
    selective = []
    for threshold in [0, .4, .55, .7, .85, .95]:
        keep = conf >= threshold
        selective.append(dict(threshold=threshold, coverage=float(keep.mean()),
                              accuracy=float(correct[keep].mean()) if keep.any() else None))
    return dict(n=len(y), accuracy=float(correct.mean()), balanced=float(balanced_accuracy_score(y, pred)),
                top2=float((classes[order[:, :2]] == y[:, None]).any(axis=1).mean()),
                report=report, classes=classes.tolist(), matrix=confusion_matrix(y, pred, labels=classes).tolist(),
                brier=float(((probs - (y[:, None] == classes)) ** 2).sum(axis=1).mean()),
                ece=sum(b["n"] * abs(b["confidence"] - b["accuracy"]) for b in bins) / len(y),
                reliability=bins, selective=selective,
                errors=Counter(f"{a} -> {b}" for a, b in zip(y, pred) if a != b))


def routing(rows: list, outcomes: list, parts: list, labels: list) -> dict:
    if any(o["allow_response_options"] is not False or o["requires_confirmation"] is not True
           or o["route"] == "confirmed_single" for o in outcomes):
        raise RuntimeError("Unsafe shadow result")
    actual = {i for i, r in enumerate(rows) if r["category"] == "compound"}
    predicted = {i for i, o in enumerate(outcomes) if o["route"] == "compound"}
    tp = len(actual & predicted)
    hits = sum(o["route"] == r["expected_route"] for r, o in zip(rows, outcomes, strict=True))
    intents = set().union(*(labels[i] for i in actual))
    return dict(accuracy=hits / len(rows), checked=sum(o["checked"] for o in outcomes),
                precision=tp / max(1, len(predicted)), recall=tp / max(1, len(actual)),
                f1=2 * tp / max(1, len(actual) + len(predicted)),
                false_positive=[rows[i]["id"] for i in sorted(predicted - actual)],
                misses=[rows[i]["id"] for i in sorted(actual - predicted)],
                exact_sets=sum(parts[i] == labels[i] for i in predicted & actual),
                per_intent={k: dict(support=sum(k in labels[i] for i in actual),
                                    detected=sum(k in parts[i] and k in labels[i] for i in actual & predicted),
                                    predicted=sum(k in parts[i] for i in predicted)) for k in sorted(intents)})
