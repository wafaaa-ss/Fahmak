"""One-pass, classification-only evaluation. No fitting or parameter selection."""
import json
from collections import Counter
from pathlib import Path
import joblib
import numpy as np
from sklearn.metrics import precision_recall_fscore_support
from src.dataset import ROOT, read_csv
from phase17d.model import Encoder
from phase17e.hardening import predict
from .audit import HERE,MODEL,COHORT,check,hashes,fixtures,dump


def summarize(y: list, pred: list, confidence: list) -> dict:
    labels = sorted(set(y))
    a,b = np.array(y),np.array(pred)
    p = np.array(confidence)
    hit = a==b
    pr,re,f,s = precision_recall_fscore_support(a,b,labels=labels,zero_division=0)
    def stats(mask: np.ndarray) -> dict:
        if not mask.any():
            return dict(n=0)
        return dict(n=int(mask.sum()),coverage=float(mask.mean()),accuracy=float(hit[mask].mean()),
                    mean_confidence=float(p[mask].mean()))
    bins = [stats(np.minimum((10*p).astype(int),9)==i) for i in range(10)]
    return dict(accuracy=hit.mean(),false_rate=1-hit.mean(),balanced=re.mean(),macro=f.mean(),
                per_class={k:dict(precision=pr[i],recall=re[i],f1=f[i],support=s[i],false_rate=1-re[i])
                           for i,k in enumerate(labels)},
                predicted_class_calibration={k:stats(b==k) for k in sorted(set(pred))},
                bins=bins,ece=sum(v["coverage"]*abs(v["accuracy"]-v["mean_confidence"]) for v in bins if v["n"]),
                selective={str(t):stats(p>=t) for t in (0,.55,.7,.85,.95)},
                low_correct=int(((p<.55)&hit).sum()),high_wrong=int(((p>=.85)&~hit).sum()),
                errors=Counter(f"{i} -> {j}" for i,j in zip(y,pred) if i!=j))


def compound_metrics(rows: list) -> dict:
    tp=fp=fn=exact=all_exact=inter=expected=returned=0
    for r in rows:
        truth = set(r["labels"].split())
        multi = len(truth)>1
        detected = r["compound"]
        guess = set(r["parts"]) if detected else set() if r["ambiguous"] else {r["intent"]}
        tp += int(multi and detected)
        fp += int(not multi and detected)
        fn += int(multi and not detected)
        all_exact += int(guess==truth)
        if multi:
            exact += int(guess==truth)
            inter += len(truth&guess)
            expected += len(truth)
            returned += len(guess)
    return dict(tp=tp,fp=fp,fn=fn,tn=len(rows)-tp-fp-fn,precision=tp/max(tp+fp,1),recall=tp/max(tp+fn,1),
                f1=2*tp/max(2*tp+fp+fn,1),exact=exact,compound_exact_rate=exact/max(tp+fn,1),
                all_exact=all_exact,member_precision=inter/max(1,returned),member_recall=inter/max(1,expected),
                member_f1=2*inter/max(1,returned+expected))


def diagnose(m,enc: Encoder,rows: list) -> dict:
    manifest = {r["id"] for r in read_csv(ROOT/"reports/metrics/dataset_split.csv")[0] if r["split"]=="train"}
    train = [r for file in ("Fahmak_200_cleaned","Fahmak_expansion_train_candidates")
             for r in read_csv(ROOT/f"data/processed/{file}.csv")[0] if r["id"] in manifest]
    check(len(train)==485,"training manifest")
    features = m.features([r["text"] for r in train],enc)
    classes = m.model.classes_.tolist()
    analysis = dict(counts=Counter(r["intent"] for r in train))
    for r in rows:
        if r["id"] not in ("B-060","B-067","B-012","B-077","B-095"):
            continue
        x = m.features([r["text"]],enc)
        scores = m.model.decision_function(x)[0]
        prob = m.probabilities(scores[None,:])[0]
        semantic = (x[:,:768]@m.model.coef_[:,:768].T)[0]
        lex = scores-semantic-m.model.intercept_
        cos = (features[:,:768]@x[:,:768].T).toarray().ravel()
        char = (features[:,768:]@x[:,768:].T).toarray().ravel()/m.weight**2
        ranking = scores.argsort()[::-1]
        details = {}
        for i in ranking:
            k = classes[i]
            indices = [j for j,t in enumerate(train) if t["intent"]==k]
            def nearest(sim):
                j = max(indices,key=sim.__getitem__)
                return dict(id=train[j]["id"],text=train[j]["text"],cosine=sim[j])
            details[k] = dict(score=scores[i],prob=prob[i],semantic=semantic[i],
                              bias=m.model.intercept_[i],char=lex[i],nearest_e5=nearest(cos),
                              nearest_char=nearest(char),mean_e5=cos[indices].mean())
        analysis[r["id"]] = dict(margin=scores[ranking[0]]-scores[ranking[1]],classes=details)
    return analysis


def run(out: Path) -> None:
    freeze = json.loads((out/"freeze.json").read_text())
    check(hashes()==freeze["hashes"],"frozen inputs changed")
    check(not (out/"scores.json").exists(),"use a separate run directory")
    dialect,compounds = fixtures()
    m = joblib.load(MODEL)
    enc = Encoder()
    texts = [r[2] for r in dialect]
    p = m.probabilities(m.scores(texts,enc))
    pred = m.model.classes_[p.argmax(1)].tolist()
    d = summarize([r[0] for r in dialect],pred,p.max(1).tolist())
    d["rows"] = [dict(label=k,variant=v,text=t,prediction=g,confidence=c)
                 for (k,v,t),g,c in zip(dialect,pred,p.max(1))]
    groups = [pred[i:i+6] for i in range(0,len(pred),6)]
    d["pair_consistency"] = sum(sum(n*(n-1)//2 for n in Counter(g).values()) for g in groups)/(15*len(groups))
    d["all_consistent"] = sum(len(set(g))==1 for g in groups)
    d["variant_hits"] = Counter(r["variant"] for r in d["rows"] if r["label"]==r["prediction"])
    c = [dict(r,**predict(m,r["text"],encoder=enc)) for r in compounds]
    dev = read_csv(COHORT)[0]
    devp = m.probabilities(m.scores([r["text"] for r in dev],enc))
    singles = [i for i,r in enumerate(dev) if len(json.loads(r["expected_intents"]))==1]
    old = summarize([json.loads(dev[i]["expected_intents"])[0] for i in singles],
                    m.model.classes_[devp[singles].argmax(1)].tolist(),devp[singles].max(1).tolist())
    ambiguous = [(r["id"],devp[i].max()) for i,r in enumerate(dev) if r["category"]=="ambiguous"]
    analysis = diagnose(m,enc,dev)
    result = dict(dialect=d,compound=compound_metrics(c),controls=c,prior=old,ambiguous=ambiguous,diagnostics=analysis)
    dump(out/"scores.json",result)
    print(result["compound"],[(x["kind"],x["compound"],x["parts"]) for x in c])
    print({k:v for k,v in d.items() if k not in ("rows","bins","predicted_class_calibration")})
    print("prior",old["low_correct"],old["high_wrong"],old["ece"],sum(v>=.85 for _,v in ambiguous))
    for key in ("B-060","B-067"):
        a = analysis[key]
        print(key,a["margin"],list(a["classes"])[:4])
        for k in ("OTHER","GENERAL_NEEDS","CONTACT_FAMILY"):
            print(k,a["classes"][k])


if __name__=="__main__":
    run(HERE/"local")
