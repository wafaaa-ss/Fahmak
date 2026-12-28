"""Independent review package for a completed experiment. Never writes decisions."""
from collections import Counter
import json
from pathlib import Path
import sys

from sklearn.feature_extraction.text import TfidfVectorizer
from src.dataset import read_csv, write_csv, normalize
from scripts.evaluate_routing import REVISED
from .audit import audit, LOCAL


def prepare(out: Path, cohort: Path) -> None:
    dest = out / "review"
    hashes = json.loads((out / "sources.json").read_text())["hashes"]
    train, _, rows = audit(dest, cohort)
    if hashes != json.loads((dest / "sources.json").read_text())["hashes"]:
        raise ValueError("Sources changed since scoring")
    pending = read_csv(out / "pending.csv")[0] if (out / "pending.csv").exists() else []
    if {r["id"] for r in pending} != {r["id"] for r in rows if r["review_status"] == "pending"}:
        raise ValueError("Review cohort mismatch")
    x = TfidfVectorizer(analyzer="char", ngram_range=(2,5), preprocessor=normalize)
    features = x.fit_transform([r["text"] for r in train])
    if not pending:
        return
    sim = (x.transform([r["text"] for r in pending]) @ features.T).toarray()
    errors = Counter((r["expected_intents"], r["prediction"]) for r in pending
                     if "label disagreement" in r["reasons"])
    for r, scores in zip(pending, sim):
        reasons = [v for v in r["reasons"].split(", ") if v not in ("approved", "pending independent review")]
        nearest = train[scores.argmax()]
        r.update(nearest_id=nearest["id"], lexical_similarity=float(scores.max()),
                 nearest_label=nearest["intent"])
        if errors[r["expected_intents"], r["prediction"]] > 1:
            reasons.append("recurring confusion")
        if len(json.loads(r["expected_intents"])) == 1 and nearest["intent"] != r["prediction"]:
            reasons.append("lexical disagreement")
        r["priority"] = len(reasons) + 2 * ("label disagreement" in reasons)
        r["reasons"] = ", ".join(reasons) or "pending independent review"
    write_csv(dest / "queue.csv", sorted(pending, key=lambda r: -r["priority"]), list(pending[0]))


if __name__ == "__main__":
    prepare(Path(sys.argv[1]) if len(sys.argv)>1 else max(LOCAL.glob("*/comparison.csv")).parent,
            Path(sys.argv[2]) if len(sys.argv)>2 else REVISED)
