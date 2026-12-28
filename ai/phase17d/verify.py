"""Replay the frozen finalist from scratch and check paired predictions."""
import json
from pathlib import Path
import sys
from scipy.stats import binomtest
from src.dataset import ROOT, read_csv
from scripts.evaluate_routing import REVISED
from .audit import LOCAL, audit
from .model import Candidate, Encoder, settings


def replay(out: Path, cohort: Path) -> None:
    dest = out / "replay"
    train, val, rows = audit(dest, cohort)
    if (dest / "sources.json").read_bytes() != (out / "review/sources.json").read_bytes():
        raise ValueError("Source mismatch")
    cfg = settings()
    spec = next(item for item in cfg["models"] if item[0] == "semantic-char")
    candidate = Candidate(spec, cfg["seed"])
    encoder = Encoder()
    candidate.fit(train, encoder)
    candidate.calibrate(val, encoder)
    scores = candidate.scores([r["text"] for r in rows], encoder)
    result = json.loads((out / "semantic-char.json").read_text(encoding="utf8"))
    base = json.loads((out / "baseline.json").read_text(encoding="utf8"))
    pred = candidate.model.classes_[scores.argmax(axis=1)].tolist()
    if pred != [r["prediction"] for r in result["diagnostics"]] or abs(result["temperature"]-candidate.temperature)>1e-5:
        raise ValueError("Replay diverged")
    wins = losses = 0
    for r, p, b in zip(rows, pred, base["diagnostics"], strict=True):
        labels = json.loads(r["expected_intents"])
        if len(labels) == 1:
            wins += int(p in labels and b["prediction"] not in labels)
            losses += int(p not in labels and b["prediction"] in labels)
    paired = dict(wins=wins, losses=losses, p=binomtest(wins,wins+losses).pvalue if wins+losses else 1.)
    (dest / "paired.json").write_text(json.dumps(paired))
    print(paired)
    for k in ("errors","selective","temperature","unscaled_ece","nominal_interval","pairs"):
        print(k,result[k])
    for k, v in result["routes"].items():
        print(k, v["checked"], v["policy_ms_total"], v["misses"])
    for k in result["classes"]:
        a,b = [r["report"][k] for r in (base,result)]
        if a != b:
            print(k, b["support"], round(a["f1-score"],3), round(b["f1-score"],3))


if __name__ == "__main__":
    replay(Path(sys.argv[1]) if len(sys.argv)>1 else max(LOCAL.glob("*/comparison.csv")).parent,
           Path(sys.argv[2]) if len(sys.argv)>2 else REVISED)
