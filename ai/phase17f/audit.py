"""Preflight only. No scoring, review decisions or training."""
import csv
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path
from sklearn.feature_extraction.text import TfidfVectorizer
from src.dataset import ROOT, LABELS, read_csv, write_csv, normalize
from phase17e.probes import CASES, DIALECT
from phase17d.run import PAIRS

HERE = Path(__file__).parent
D = ROOT/"phase17d/local/20261227-231506-282666"
MODEL = D/"semantic-char.joblib"
E = ROOT/"phase17e/local"
COHORT = ROOT/"data/evaluation/routing_evaluation_v0.2.csv"
HISTORY = ROOT/"reports/metrics/routing_17c_review_audit.csv"
FILES = [HERE/"dialect.tsv", HERE/"compound.tsv", MODEL, ROOT/"config/intents.json",
         ROOT/"phase17e/hardening.py",ROOT/"phase17d/model.py",COHORT,HISTORY,
         E/"review.csv",D/"review/queue.csv",ROOT/"reports/metrics/dataset_split.csv",
         ROOT/"data/processed/Fahmak_200_cleaned.csv",ROOT/"data/processed/Fahmak_expansion_train_candidates.csv"]


def check(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def hashes() -> dict:
    return {p.relative_to(ROOT).as_posix():sha256(p.read_bytes()).hexdigest() for p in FILES}


def dump(path: Path, obj: object) -> None:
    with path.open("x",encoding="utf8") as f:
        json.dump(obj,f,indent=2,ensure_ascii=False,allow_nan=False,default=lambda x:x.item())


def fixtures() -> tuple[list,list]:
    def read(name: str) -> list:
        with (HERE/name).open(encoding="utf8") as f:
            return list(csv.DictReader(f,delimiter="\t"))
    dialect = [(r["label"],k,v) for r in read("dialect.tsv") for k,v in r.items() if k!="label"]
    compounds = read("compound.tsv")
    check(len(dialect)==48 and len(compounds)==24,"fixture count")
    check(all(k in LABELS and t for k,_,t in dialect),"dialect labels")
    for r in compounds:
        labels = r["labels"].split()
        check(bool(labels) and set(labels)<=set(LABELS) and len(set(labels))==len(labels),"compound labels")
    return dialect,compounds


def screen(texts: list, refs: list) -> dict:
    keys = list(map(normalize,texts))
    check(all(keys) and len(keys)==len(set(keys)) and not set(keys)&set(map(normalize,refs)),"duplicate")
    x = TfidfVectorizer(analyzer="char",ngram_range=(2,5),preprocessor=normalize).fit_transform(texts+refs)
    n = len(texts)
    s = (x[:n]@x[n:].T).toarray()
    return dict(references=len(refs),max_similarity=float(s.max()),
                flags=[(texts[i],refs[j],float(s[i,j])) for i,j in zip(*((s>=.82).nonzero()))])


def index(path: Path, ids: set) -> dict:
    rows = read_csv(path)[0]
    check(Counter(r["id"] for r in rows)==Counter(ids),path.name)
    return {r["id"]:r for r in rows}


def review() -> list:
    ids = {f"B-{i:03}" for i in range(1,101)}
    curr = index(COHORT,ids)
    orig = index(COHORT.with_name("routing_evaluation_v0.1.csv"),ids)
    earlier = index(D/"review/queue.csv",ids-{"B-060"})
    latest = index(E/"review.csv",ids)
    hist = index(HISTORY,ids)
    definitions = json.loads((ROOT/"config/intents.json").read_text(encoding="utf8"))
    check({int(d["intent_id"]):d["intent_name"] for d in definitions}==dict(enumerate(LABELS,1)),"mapping")
    queue = []
    for key,r in curr.items():
        h,o,a = hist[key],orig[key],latest[key]
        confirmed = key=="B-060"
        check(h["review_source"]==("human_chat" if confirmed else "ai_assisted") and
              h["applied"]==str(confirmed) and h["review_status"]==r["review_status"]==
              ("human_confirmed" if confirmed else "pending") and
              h["original_status"]==o["review_status"]=="pending",key+" provenance")
        check(h["original_text"]==o["text"]==r["text"] and h["rationale"].strip(),key)
        for field in ("category","expected_intents","expected_route"):
            check(h["original_"+field]==o[field] and
                  r[field]==h[("proposed_" if confirmed else "original_")+field],key+field)
        labels = json.loads(r["expected_intents"])
        check(set(labels)<=set(LABELS) and len(set(labels))==len(labels)==
              {"compound":2,"ambiguous":0}.get(r["category"],1), key)
        for export in [a] if confirmed else [a,earlier[key]]:
            check(all(export[k]==v for k,v in r.items()),key+" export mismatch")
        if confirmed:
            check(h["reviewer"].strip() and labels==["GENERAL_NEEDS"],key)
            continue
        reasons = [a["flags"]]
        if r["category"]=="ambiguous":
            reasons.append("ambiguous reference")
        if float(a["margin"])<.09:
            reasons.append("narrow score gap")
        if set([a["runner"],a["prediction"]])=={"OTHER","GENERAL_NEEDS"}:
            reasons.append("open vs specific")
        tier = 1 if h["recommendation"]!="approved" or "mismatch" in a["flags"] or "incomplete" in a["flags"] else 2 if len(reasons)>1 or "boundary" in a["flags"] else 3
        queue.append(dict(tier=tier,**r,reason=" / ".join(reasons),prediction=a["prediction"],
                          runner=a["runner"],confidence=a["confidence"],origin=h["review_source"],
                          prior_suggestion=h["recommendation"],rationale=h["rationale"],applied=h["applied"]))
    return sorted(queue,key=lambda x:(x["tier"],x["id"]))


def preflight(out: Path) -> None:
    rows = review()
    dialect,compound = fixtures()
    refs = {t for _,t,_ in CASES}|{t for ts in DIALECT.values() for t in ts}|{t for ts in PAIRS for t in ts}
    for directory in ("data","reports"):
        for path in (ROOT/directory).rglob("*.csv"):
            for r in read_csv(path)[0]:
                refs.update(r[k] for k in ("text","Question","clean_text","original_text","proposed_text") if r.get(k))
    for d in json.loads((ROOT/"config/intents.json").read_text(encoding="utf8")):
        refs.update(d["positive_examples"])
    audit = screen([t for _,_,t in dialect]+[r["text"] for r in compound],sorted(refs))
    print(audit,Counter(r["tier"] for r in rows))
    check(not audit["flags"],"inspect near duplicates before scoring")
    out.mkdir(parents=True,exist_ok=True)
    write_csv(out/"pending.csv",rows,list(rows[0]))
    write_csv(out/"blind.csv",[dict(id=r["id"],text=r["text"]) for r in rows],["id","text"])
    dump(out/"freeze.json",dict(hashes=hashes(),overlap=audit))


if __name__=="__main__":
    preflight(HERE/"local")
