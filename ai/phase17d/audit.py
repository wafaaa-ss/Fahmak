"""Audit frozen sources. No dataset writes."""
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from src.dataset import ROOT, LABELS, normalize, read_csv, write_csv
from src.preprocessing.text_normalizer import normalize_arabic
from src.classification.intent_router import _text_guard
from scripts.evaluate_routing import REVISED, TARGETS

LOCAL = Path(__file__).parent / "local"


def audit(out: Path, cohort: Path = REVISED) -> tuple[list, list, list]:
    hashes = {}

    def read(path: Path) -> list:
        hashes[str(path)] = sha256(path.read_bytes()).hexdigest()
        return read_csv(path)[0]

    split = read(ROOT / "reports/metrics/dataset_split.csv")
    roles = {r["id"]: r["split"] for r in split}
    data = read(ROOT / "data/processed/Fahmak_200_cleaned.csv")
    data += read(ROOT / "data/processed/Fahmak_expansion_train_candidates.csv")
    notes = {r["id"]: r for r in read(ROOT / "reports/Fahmak_expansion_label_audit.csv")}
    raw = {r["id"]: r for r in read(ROOT / "data/raw/Fahmak_expansion_400.csv")}
    evaluation = read(cohort)
    problems = []
    fatal = []
    counts = Counter()
    if len(roles) != len(split) or Counter(roles.values()) != dict(train=485, validation=30, test=30) or Counter(roles.keys()) != Counter(r["id"] for r in data):
        raise ValueError("Frozen split mismatch")
    if len(evaluation) != 100 or len({r["id"] for r in evaluation}) != 100:
        raise ValueError("Expected 100 unique cases")

    def flag(r: dict, issue: str, confidence: str = "high", stop: bool = False) -> None:
        problems.append(dict(id=r["id"], text=r["text"], existing=r.get("intent", r.get("expected_intents")),
                             issue=issue, confidence=confidence, action="Adjudicate against guidelines in a new version"))
        if stop:
            fatal.append(r["id"])

    for r in data + evaluation:
        if not all((r.get(k) or "").strip() for k in ("text", "group_id", "source")) or not any(c.isalpha() for c in r["text"]):
            flag(r, "missing or malformed", stop=True)
            continue
        if "intent" in r:
            if r["intent"] not in LABELS or not r["dialect"]:
                flag(r, "invalid label or dialect", stop=True)
            if roles[r["id"]] == "train":
                counts[r["intent"]] += 1
            if r.get("clean_text", normalize_arabic(r["text"])) != normalize_arabic(r["text"]):
                flag(r, "normalizer drift")
            if _text_guard(normalize_arabic(r["text"])):
                flag(r, "compound or ambiguous cue in single label", "medium")
            if r["id"] in raw and raw[r["id"]]["intent"] != r["intent"]:
                flag(r, "existing change from " + raw[r["id"]]["intent"] + ", verify authorization")
            if notes.get(r["id"], {}).get("action") == "hold":
                flag(r, "held example in manifest", stop=True)
            if notes.get(r["id"], {}).get("action") == "relabel":
                note = notes[r["id"]]
                flag(r, f"Prior proposal {note['proposed_intent']} / {note['reason']}")
        else:
            labels = json.loads(r["expected_intents"])
            if (r["review_status"] not in ("human_confirmed", "pending")
                    or r["expected_route"] != TARGETS.get(r["category"])
                    or len(labels) != len(set(labels)) or not set(labels) <= set(LABELS)
                    or len(labels) != {"compound": 2, "ambiguous": 0}.get(r["category"], 1)
                    or r["input_source"] not in ("text", "asr")
                    or (r["input_source"] == "asr" and r["asr_certain"] != "false")):
                flag(r, "inconsistent annotation", stop=True)
    rows = data + evaluation
    keys = [normalize(r["text"] or "") for r in rows]
    x = TfidfVectorizer(analyzer="char", ngram_range=(2, 5)).fit_transform(keys)
    sim = (x @ x.T).toarray()
    for i, r in enumerate(rows):
        for j in range(i):
            s = rows[j]
            exact = keys[i] == keys[j]
            family = r["group_id"] == s["group_id"]
            if exact or family or sim[i, j] >= .82:
                cross = roles.get(r["id"], "dev") != roles.get(s["id"], "dev")
                reason = "duplicate" if exact else "family" if family else "near"
                if cross:
                    reason += " cross-split"
                if r.get("intent") != s.get("intent") and "intent" in r:
                    reason += " label conflict"
                flag(r, f"{reason} {s['id']} {sim[i,j]:.3f}", stop=cross and (exact or family))
    for r in data:
        if roles[r["id"]] == "train" and counts[r["intent"]] < 15:
            flag(r, "limited training support (<15)", "medium")
    out.mkdir(parents=True, exist_ok=True)
    write_csv(out / "issues.csv", problems, ["id", "text", "existing", "issue", "confidence", "action"])
    (out / "sources.json").write_text(json.dumps(dict(hashes=hashes, train=counts,
        issues=len(problems), fatal=fatal), indent=2))
    if fatal or set(counts) != set(LABELS):
        raise ValueError("Review issues.csv before fitting")
    return tuple([r for r in data if roles[r["id"]] == role] for role in ("train", "validation")) + (evaluation,)


if __name__ == "__main__":
    audit(LOCAL / "audit")
