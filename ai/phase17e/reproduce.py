"""Read-only replay of the archived finalist and historical scoring records."""
import json
from pathlib import Path
from collections import Counter
from hashlib import sha256
import joblib
import numpy as np
from phase17d.model import Encoder, settings
from phase17d.policy import simulate, clauses
from src.dataset import ROOT, read_csv
from scripts.evaluate_routing import REVISED, DATA

D = ROOT / "phase17d/local/20261227-231506-282666"
MODEL = D / "semantic-char.joblib"
OUT = Path(__file__).parent / "local"


def save(name: str, data: object) -> None:
    OUT.mkdir(exist_ok=True)
    with (OUT / name).open("x", encoding="utf8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False, default=lambda x: x.item())


def replay() -> None:
    m = joblib.load(MODEL)
    enc = Encoder()
    rows = read_csv(REVISED)[0]
    texts = [r["text"] for r in rows]
    archived = json.loads((D / "semantic-char.json").read_text(encoding="utf8"))
    scores = m.scores(texts, enc)
    pred = m.model.classes_[scores.argmax(1)]
    p = m.probabilities(scores).max(1)
    gap = np.diff(np.sort(scores)[:, -2:]).ravel()
    pieces = [clauses(t) for t in texts]
    flat = [t for g in pieces if len(g)>1 for t in g]
    lookup = dict(zip(flat, m.model.classes_[m.scores(flat, enc).argmax(1)]))
    info = dict(model_sha=sha256(MODEL.read_bytes()).hexdigest())
    for mode in ("legacy","segments","confidence"):
        routes = []
        for i,r in enumerate(rows):
            parts = {lookup[t] for t in pieces[i]} if len(pieces[i])>1 else set()
            o = simulate(r,pred[i],gap[i],p[i],parts,None,mode,settings())
            routes.append(o["route"])
            ref = archived["diagnostics"][i]
            assert ref["id"] == r["id"] and pred[i] == ref["prediction"]
            assert abs(p[i]-ref["confidence"]) < 1e-4
            if mode == "segments":
                assert routes[-1] == ref["route"]
        info[mode] = [sum(a==b["expected_route"] for a,b in zip(routes,rows)),
                      sum(a=="compound" and b["category"]=="compound" for a,b in zip(routes,rows)),
                      routes.count("compound")]
    info["candidate"] = sum([a]==json.loads(b["expected_intents"]) for a,b in zip(pred,rows))
    info["family"] = [(r["id"],r["text"],float(p[i]),float(gap[i])) for i,r in enumerate(rows) if pred[i]=="CONTACT_FAMILY"]
    metrics = ROOT / "reports/metrics"
    manifest = read_csv(metrics/"dataset_split.csv")[0]
    source = read_csv(ROOT/"data/processed/Fahmak_200_cleaned.csv")[0]
    for split,file in [("validation","validation_confidence"),("test","final_test_results")]:
        records = read_csv(metrics/(file+".csv"))[0]
        ids = {r["id"] for r in manifest if r["split"]==split}
        assert Counter(r["Question"] for r in records) == Counter(r["clean_text"] for r in source if r["id"] in ids)
        info[split] = [sum(r["Actual"]==r["Prediction"] for r in records),len(records)]
    for path in (DATA,REVISED):
        version = path.stem[-4:]
        records = [r for r in read_csv(metrics/f"routing_17c_{version}_results.csv")[0] if r["mode"]=="no_verifier"]
        assert [r["text"] for r in records]==texts
        singles = [r for r in records if len(json.loads(r["expected_intents"]))==1]
        info[version] = [sum([r["raw_intent"]]==json.loads(r["expected_intents"]) for r in singles),len(singles)]
    print(info)
    save("replay.json",info)


if __name__ == "__main__":
    replay()
