"""Publish the user-authorized annotation revision. Never fit or save a model."""
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

import joblib
import numpy as np
from scipy.special import softmax
from scipy.stats import binomtest

from scripts import evaluate_routing as ev
from scripts.process_routing_review import AUDIT, publish, reconcile, workbook
from phase17d.metrics import classification, routing
from phase17d.model import Encoder
from phase17d.policy import Evidence, simulate
from phase17f.audit import D, E, HERE, check, dump, read_csv, ROOT
from phase17f.evaluate import summarize

KEY = "B-060"
OUT = ROOT / "annotation_revisions/v0.3"
QUESTION = "بدك أوصل شاحن الموبايل بالمقبس؟"


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf8"))


def digest(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def one(rows: list, key: str = KEY) -> dict:
    row, = [r for r in rows if r["id"] == key]
    return row


def revision() -> tuple[list, dict]:
    original, prev = ev.cases(ev.DATA), ev.cases(ev.REVISED)
    reconstructed, _ = reconcile(original, workbook("routing_review.xlsx"),
                                  workbook("routing_review_ai_assisted.xlsx"))
    check(reconstructed == prev, "Workbook history differs")
    initial, withdrawn = one(original), one(prev)
    check(initial["text"] == withdrawn["text"] == QUESTION, "Question mismatch")
    current = dict(initial, review_status="human_confirmed")
    rows = [current if r["id"] == KEY else r.copy() for r in prev]
    check(rows == [dict(r, review_status=current["review_status"]) if r["id"] == KEY else r
                   for r in original], "Unrelated changes")
    for file in ("raw/Fahmak_expansion_400.csv","processed/Fahmak_expansion_train_candidates.csv"):
        check(one(read_csv(ROOT/"data"/file)[0],"FA-NEW-0138")["intent"]=="OTHER", file)
    event = dict(id=KEY, date="2026-12-28", source="human_chat", reviewer="User (chat)",
                 action="withdraw_previous_correction_and_restore_original",
                 instruction="I am explicitly withdrawing my previous human annotation correction for B-060.",
                 original_v01=initial, withdrawn_v02=withdrawn, historical_entry=one(read_csv(AUDIT)[0]),
                 recommended_intent="OTHER", accepted_v03=current,
                 prior_sha256=digest(ev.REVISED), original_sha256=digest(ev.DATA))
    return rows,event


def baseline(rows: list, out: Path) -> None:
    old = read_csv(ev.OUT/"routing_17c_v0.2_results.csv")[0]
    reference = read_csv(ev.OUT/"routing_17c_v0.1_results.csv")[0]
    report = dict(dataset_sha256=digest(ev.CURRENT), modes={}, overlap=ev.overlap(rows))
    check(not report["overlap"]["normalized_matches"] and not report["overlap"]["near_ids"],"overlap")
    results = []
    for mode in ("no_verifier","mock_oracle","mock_agree"):
        scored = []
        new = [r for r in reference if r["mode"]==mode]
        for r, prior, expected in zip(rows,[r for r in old if r["mode"]==mode],new,strict=True):
            check(prior["id"]==r["id"]==expected["id"] and prior["text"]==r["text"] and
                  all(prior[k]==expected[k] for k in ("raw_intent","route","candidate_intent","reason")),
                  "Archived prediction mismatch")
            labels = json.loads(r["expected_intents"])
            hit = prior["raw_intent"]==labels[0] if len(labels)==1 else None
            check(prior["requires_confirmation"]=="True" and prior["allow_response_options"]=="False","safety")
            scored.append(dict(prior,**r,intent_correct=hit,requires_confirmation=True,allow_response_options=False))
        report["modes"][mode] = dict(overall=ev.metrics(scored),by_category={
            k:ev.metrics([r for r in scored if r["category"]==k]) for k in ev.TARGETS})
        results.extend(scored)
    publish(out/"baseline_results.csv",results)
    dump(out/"baseline_metrics.json",report)


def rescore(rows: list, out: Path) -> None:
    enc = Encoder()
    evidence = Evidence(enc)
    cfg = load(D/"settings.json")
    texts = [r["text"] for r in rows]
    labels = [set(json.loads(r["expected_intents"])) for r in rows]
    idx = [i for i,s in enumerate(labels) if len(s)==1]
    y = np.array([next(iter(labels[i])) for i in idx])
    confirmed, = [i for i,r in enumerate(rows) if r["review_status"]=="human_confirmed"]
    summary = []
    for entry in read_csv(D/"comparison.csv")[0]:
        name = entry["name"]
        archived = load(D/(name+".json"))
        model = joblib.load(D/(name+".joblib"))
        scores = model.scores(texts,enc)
        proba = model.probabilities(scores)
        classes = model.model.classes_
        pred = classes[scores.argmax(1)]
        diag = archived["diagnostics"]
        for i,(r,d) in enumerate(zip(rows,diag,strict=True)):
            check(r["id"]==d["id"] and pred[i]==d["prediction"] and
                  abs(proba[i].max()-d["confidence"])<.0001,"Prediction drift "+name)
        report = classification(y,proba[idx],classes)
        raw = classification(y,softmax(scores[idx],axis=1),classes)
        hits = int((pred[idx]==y).sum())
        report.update(nominal_interval=list(binomtest(hits,len(y)).proportion_ci()),
                      unscaled_ece=raw["ece"],unscaled_brier=raw["brier"],temperature=model.temperature,
                      confirmed_only=[dict(diag[confirmed],expected=sorted(labels[confirmed]),
                                           expected_route=rows[confirmed]["expected_route"],
                                           correct=pred[confirmed] in labels[confirmed])], routes={})
        parts = [set(d["segments"]) for d in diag]
        for mode,old in archived["routes"].items():
            outcomes = [simulate(r,d["prediction"],d["margin"],d["confidence"],s,evidence,mode,cfg)
                        for r,d,s in zip(rows,diag,parts)]
            stats = routing(rows,outcomes,parts,labels)
            stats["confirmed_annotation_hits"] = int(outcomes[confirmed]["route"]==rows[confirmed]["expected_route"])
            check(round(old["accuracy"]*100)-old["confirmed_annotation_hits"] ==
                  round(stats["accuracy"]*100)-stats["confirmed_annotation_hits"],"Route drift "+name)
            report["routes"][mode] = stats
        check(report["confirmed_only"][0]["correct"],name)
        dump(out/(name+".json"),report)
        summary.append(dict(model=name,correct=hits,n=len(y),accuracy=report["accuracy"],balanced=report["balanced"],
                            macro=report["report"]["macro avg"]["f1-score"],weighted=report["report"]["weighted avg"]["f1-score"],
                            top2=report["top2"],ece=report["ece"],brier=report["brier"],
                            **{k:v["accuracy"] for k,v in report["routes"].items()}))
        if name=="semantic-char":
            dump(out/"phase17f_prior.json",summarize(y.tolist(),pred[idx].tolist(),proba[idx].max(1).tolist()))
            features = model.features(texts,enc)
            semantic = features[:,:768]@model.model.coef_[:,:768].T + model.model.intercept_
            ablations = {str(w):classification(y,model.probabilities((semantic+w*(scores-semantic))[idx]),classes)
                         for w in (1.,.5,0.)}
            review = read_csv(E/"review.csv")[0]
            record = one(review)
            check(record["prediction"]==pred[confirmed] and record["text"]==QUESTION,"17E mismatch")
            record.update(rows[confirmed],flags="confirmed diagnostic only, scope boundary",
                          prior_reason="User explicitly withdrew the v0.2 correction and restored OTHER.")
            publish(out/"phase17e_review.csv",review)
            routes = load(E/"analysis.json")["routing"]
            for mode,stats in routes.items():
                observed = record["route"] if mode=="experimental" else diag[confirmed]["route"]
                counts = Counter(stats["routes"])
                counts["clear / "+observed] -= 1
                counts["unsupported / "+observed] += 1
                stats["routes"] = +counts
                stats["correct"] = sum(n for k,n in counts.items() if ev.TARGETS[k.split(" / ")[0]]==k.split(" / ")[1])
            check(routes["experimental"]["correct"]==sum(r["route"]==r["expected_route"] for r in review),"17E route totals")
            dump(out/"phase17e_analysis.json",dict(routing=routes,ablations=ablations,candidate_hits=hits))
    publish(out/"comparison.csv",summary)


if __name__=="__main__":
    rows,event = revision()
    publish(ev.CURRENT,rows)
    check(ev.cases(ev.CURRENT)==rows,"version round trip")
    OUT.mkdir(parents=True,exist_ok=False)
    dump(OUT/"decision.json",dict(event,dataset_sha256=digest(ev.CURRENT)))
    baseline(rows,OUT)
    rescore(rows,OUT)
    print("Completed",OUT)
