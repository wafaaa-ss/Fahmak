"""Build the v0.4 routing cohort from the paired v3 review, without inference."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess

from openpyxl import load_workbook
from scripts import evaluate_routing as ev
from src.dataset import LABELS, ROOT, read_csv, write_csv

BASE = ROOT / "phase17e/local/annotation_review_recommendations/Fahmak_Phase17F_reviewed_final_v3"
CSV, BOOK = BASE.with_suffix(".csv"), BASE.with_suffix(".xlsx")
BLIND, PENDING = [ROOT / "phase17f/local" / name for name in ("blind.csv","pending.csv")]
DECISION = ROOT / "annotation_revisions/v0.3/decision.json"
OUT = ROOT / "annotation_revisions/v0.4"
EXPECTED = {f"B-{n:03}" for n in range(1,101)} - {"B-060"}
HEAD = ("ID (locked)", "Original text (locked)", "Number of independent requests",
        "Human-reviewed intent(s)", "Human category", "Human route", "Review status",
        "Reviewer ID / team alias", "Review date (YYYY-MM-DD)", "Rationale / evidence",
        "Uncertainty / context needed", "Transcript status",
        "Proposed text revision (separate version only)", "Additional notes")


def require(ok: bool, reason: str) -> None:
    if not ok:
        raise ValueError(reason)


def digest(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def index(rows: list, field: str = "id") -> dict:
    require(Counter(r[field] for r in rows) == Counter(EXPECTED), "Missing, extra or duplicate IDs")
    return {r[field]:r for r in rows}


def review() -> dict:
    rows, fields = read_csv(CSV)
    require(tuple(fields)==HEAD and all(None not in r for r in rows), "CSV schema")
    book = load_workbook(BOOK,read_only=True,data_only=False)
    try:
        header,*cells = book["Human Review"].values
        require(header==HEAD and [[str(v) if v is not None else "" for v in row] for row in cells]
                == [list(r.values()) for r in rows], "Workbook and CSV differ")
        definitions = json.loads((ROOT/"config/intents.json").read_text(encoding="utf8"))
        refs = [(d["intent_name"],d["arabic_name"],d["arabic_description"]) for d in definitions]
        require([r[0] for r in refs]==LABELS and Counter(list(book["Intent Reference"].values)[1:])
                ==Counter(refs), "Vocabulary mismatch")
    finally:
        book.close()
    return index(rows,HEAD[0])


def merge(base: list, decisions: dict) -> list:
    blind = index(read_csv(BLIND)[0])
    pending = index(read_csv(PENDING)[0])
    history = json.loads(DECISION.read_text(encoding="utf8"))
    require(history["dataset_sha256"]==digest(ev.CURRENT), "v0.3 checksum")
    result = []
    for row in base:
        key = row["id"]
        if key=="B-060":
            require(row==history["accepted_v03"] and json.loads(row["expected_intents"])==["OTHER"],key)
            result.append(dict(row,probable_intents="[]",evidence_status="prior_confirmation",
                               review_source="v0.3/decision.json",reviewer=history["reviewer"],
                               review_date=history["date"],transcript_status="not_applicable",
                               uncertainty="",source_rationale=history["instruction"],review_notes=history["action"]))
            continue
        (_,text,count,raw,cat,route,status,alias,date,reason,uncertainty,transcript,edit,notes) = (
            decisions[key][k] for k in HEAD)
        require(text==row["text"]==blind[key]["text"] and
                all(pending[key][k]==v for k,v in row.items()),key+" source drift")
        require(alias=="team_reviewer_01" and date=="2026-12-28" and reason.strip() and not edit,key+" provenance")
        labels = raw.split(" | ") if raw else []
        expected = json.loads(row["expected_intents"])
        if key=="B-030":
            expected = ["EMOTIONAL_STATE","SLEEP_REQUEST"]
        require(labels==expected and set(labels)<=set(LABELS) and count==("2" if cat=="compound" else "1"),
                key+" intent or ordering")
        require(cat==row["category"] and route==row["expected_route"]==ev.TARGETS[cat],key+" route")
        asr = cat=="asr_error"
        unresolved = asr or cat=="ambiguous"
        require(status==("needs_revision" if unresolved else "approved"),key+" status")
        require(transcript==("needs_audio_or_transcript_review" if asr else "not_applicable"),key+" transcript")
        if cat=="ambiguous":
            require(not labels and uncertainty.strip() not in ("","None"),key+" ambiguity")
        if asr:
            require(row["asr_certain"]=="false" and len(labels)==1,key+" ASR")
        result.append(dict(row,category=cat,expected_route=route,review_status=status,
                           expected_intents=json.dumps([] if unresolved else labels,separators=(",",":")),
                           probable_intents=json.dumps(labels if asr else []),
                           evidence_status={"asr_error":"asr_pending","ambiguous":"ambiguous"}.get(cat,"approved"),
                           review_source=CSV.name,reviewer=alias,review_date=date,transcript_status=transcript,
                           uncertainty=uncertainty,source_rationale=reason,review_notes=notes))
    require(Counter(r["evidence_status"] for r in result)==dict(approved=66,ambiguous=17,
            asr_pending=16,prior_confirmation=1),"Unexpected review distribution")
    require(len({r["text"] for r in result})==100,"Duplicate questions")
    return result


def validate_export(path: Path) -> list:
    rows,fields = read_csv(path)
    expected = merge(ev.cases(ev.CURRENT),review())
    require(rows==expected and fields==list(expected[0]),"v0.4 export mismatch")
    return rows


def build() -> None:
    require(subprocess.check_output(["git","branch","--show-current"],cwd=ROOT,text=True).strip()
            =="feature/intent-classification","Unexpected branch")
    require(not ev.REVIEWED.exists() and not OUT.exists(),"Existing revision protected")
    rows = merge(ev.cases(ev.CURRENT),review())
    train = {r["id"] for r in read_csv(ROOT/"reports/metrics/dataset_split.csv")[0]}
    require(not train.intersection(r["id"] for r in rows),"Training ID collision")
    for name in ("raw/Fahmak_expansion_400.csv","processed/Fahmak_expansion_train_candidates.csv"):
        require([r["intent"] for r in read_csv(ROOT/"data"/name)[0] if r["id"]=="FA-NEW-0138"]==["OTHER"],name)
    overlap = ev.overlap(rows)
    require(not overlap["near_ids"] and not overlap["normalized_matches"],"Possible leakage")
    OUT.mkdir(parents=True,exist_ok=False)
    write_csv(ev.REVIEWED,rows,list(rows[0]))
    validate_export(ev.REVIEWED)
    outputs = [ev.REVIEWED]
    for group in ("approved","ambiguous","asr_pending"):
        subset = [r for r in rows if r["evidence_status"]==group]
        file = OUT/(group+".csv")
        write_csv(file,subset,list(rows[0]))
        require(read_csv(file)[0]==subset,group)
        outputs.append(file)
    sources = [ev.DATA,ev.REVISED,ev.CURRENT,DECISION,BOOK,CSV,BLIND,PENDING,ROOT/"config/intents.json"]
    summary = {k:Counter(r[k] for r in rows) for k in ("evidence_status","review_status","category","expected_route")}
    summary.update(overlap=overlap,sha256={p.relative_to(ROOT).as_posix():digest(p) for p in sources+outputs})
    with (OUT/"summary.json").open("x",encoding="utf8") as f:
        json.dump(summary,f,indent=2)
    print(summary["evidence_status"],summary["category"],summary["expected_route"])


if __name__=="__main__":
    build()
