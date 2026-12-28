"""Frozen offline A/B/C comparison. No reference reaches either model."""
from collections import Counter
from difflib import SequenceMatcher
import hashlib
import json
from importlib.metadata import version
import math
from pathlib import Path
import re
from statistics import median
from time import perf_counter
import unicodedata

from .demo import arguments
from .legacy_baseline import decide_correction, suggest_medical_correction
from .local_model import local_model
from .speech_service import MODEL_ID, SpeechService


def normalize(text):
    text = re.sub("[ـ\u064b-\u065f\u0670]", "", unicodedata.normalize("NFC", text))
    return " ".join("".join(" " if unicodedata.category(c).startswith("P") else c
                            for c in text).split())


def distance(a, b):
    row = list(range(len(b)+1))
    for i, left in enumerate(a, 1):
        prev, row = row, [i]
        for j, right in enumerate(b, 1):
            row.append(min(prev[j]+1, row[-1]+1, prev[j-1]+(left != right)))
    return row[-1]


def changes(raw, text):
    words = text.split()
    return {(i, j, tuple(words[k:l])) for op, i, j, k, l in
            SequenceMatcher(None, raw.split(), words, autojunk=False).get_opcodes()
            if op != "equal"}


def ratio(n, d):
    return n/d if d else None


def metrics(rows, system):
    totals = Counter()
    times = []
    for row in rows:
        ref, raw, result = row["reference"], row["A"]["text"], row[system]
        text = result["text"]
        times.append(result["seconds"])
        totals["failures"] += bool(result.get("error"))
        totals["changed"] += raw != text
        totals["proposed_changes"] += result.get("proposed_text") not in (None, raw)
        totals["clarifications"] += result["decision"] == "CLARIFY"
        totals["correct_inputs"] += raw == ref
        totals["overcorrected"] += raw == ref and text != raw
        gold, applied = changes(raw, ref), changes(raw, text)
        totals["gold"] += len(gold)
        totals["applied"] += len(applied)
        totals["matched"] += len(gold & applied)
        for prefix, transform in [("raw", str), ("normalized", normalize)]:
            a, b = transform(ref), transform(text)
            for unit, x, y in [("wer", a.split(), b.split()), ("cer", a, b)]:
                key = prefix + "_" + unit
                totals[key] += distance(x, y)
                totals[key+"_den"] += len(x)
        review = result.get("review")
        if review is not None:
            for field in ("preserved", "critical_change"):
                if type(review[field]) is not bool:
                    raise ValueError("Review requires booleans")
                totals[field] += review[field]
            totals["reviewed"] += 1
    n = len(rows)
    scores = {key: ratio(totals[key], totals[key+"_den"])
              for key in ("raw_wer", "raw_cer", "normalized_wer", "normalized_cer")}
    return dict(scores, samples=n, counts=dict(totals),
                correction_precision=ratio(totals["matched"], totals["applied"]),
                correction_recall=ratio(totals["matched"], totals["gold"]),
                overcorrection=ratio(totals["overcorrected"], totals["correct_inputs"]),
                clarification=ratio(totals["clarifications"], n),
                semantic_preservation=ratio(totals["preserved"], n) if totals["reviewed"] == n else None,
                critical_change=ratio(totals["critical_change"], n) if totals["reviewed"] == n else None,
                median_s=median(times), p95_s=sorted(times)[math.ceil(.95*n)-1])


def compare(sample, service, infer):
    path = sample["audio"]
    start = perf_counter()
    try:
        raw = service.transcribe_raw(path)
        if not raw.strip():
            raise ValueError("Empty ASR")
        a = dict(text=raw, decision="RAW")
    except Exception as exc:
        raw = ""
        a = dict(text="", decision="FAILED", error=type(exc).__name__)
    a["seconds"] = perf_counter()-start
    start = perf_counter()
    b = decide_correction(suggest_medical_correction(raw))
    b["seconds"] = a["seconds"] + perf_counter()-start
    if "error" in a:
        b = a.copy()
        c = a.copy()
    else:
        start = perf_counter()
        try:
            draft = service.process_audio(path, infer)
            if draft["raw_text"] != raw:
                raise ValueError("Greedy mismatch")
            c = dict(text=draft["corrected_text"], decision=draft["decision"],
                     proposed_text=draft["proposed_text"], reason=draft["reason_code"])
            if c["reason"] in ("missing_evidence", "incomplete_evidence", "invalid_response",
                               "inconsistent_response", "model_unavailable", "model_timeout"):
                c["error"] = c["reason"]
        except Exception as exc:
            c = dict(text=raw, decision="FAILED", error=type(exc).__name__)
        c["seconds"] = perf_counter()-start
    return dict(id=sample["id"], reference=sample["reference"], A=a, B=b, C=c)


def fingerprint(args):
    digest = hashlib.sha256()
    from huggingface_hub import try_to_load_from_cache
    digest.update(str(args.device).encode())
    for package in ("torch", "transformers", "peft", "numpy", "accelerate", "safetensors"):
        digest.update(f"{package}={version(package)}".encode())
    files = sorted(Path(__file__).parent.glob("*.py"))
    files += sorted(p for p in Path(args.adapter).iterdir() if p.is_file())
    files += [Path(args.gguf), Path(args.server)]
    files += sorted(Path(args.server).parent.glob("*.dll"))
    for name in ("config.json", "generation_config.json", "model.safetensors"):
        cached = try_to_load_from_cache(MODEL_ID, name)
        if not isinstance(cached, str):
            raise FileNotFoundError(f"Expected cached Fahmak base file {name}")
        files.append(Path(cached))
    for path in files:
        digest.update(path.name.encode())
        with path.open("rb") as stream:
            digest.update(hashlib.file_digest(stream, "sha256").digest())
    return digest.hexdigest()


def read(path):
    rows = [json.loads(line) for line in Path(path).read_text(encoding="utf8").splitlines()]
    if not rows or any(not r["id"] for r in rows) or len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Require unique nonempty sample set")
    return rows


def main():
    parser = arguments()
    parser.add_argument("action", choices=["freeze", "run", "score"])
    parser.add_argument("--manifest")
    parser.add_argument("--results", default=".local/results.jsonl")
    parser.add_argument("--lock", default=".local/frozen.json")
    args = parser.parse_args()
    if args.action == "score":
        rows = read(args.results)
        if (any(row["sample_count"] != len(rows) for row in rows)
                or len({row["freeze"] for row in rows}) != 1):
            raise ValueError("Incomplete or mixed runs")
        print(json.dumps({s: metrics(rows, s) for s in "ABC"}, indent=2))
        return
    lock = Path(args.lock)
    signature = fingerprint(args)
    if args.action == "freeze":
        with lock.open("x") as out:
            json.dump(signature, out)
        return
    if json.loads(lock.read_text()) != signature:
        raise ValueError("Configuration changed")
    samples = read(args.manifest)
    if any(r["split"] != "final" or r["independently_reviewed"] is not True or
           not normalize(r["reference"]) for r in samples):
        raise ValueError("Only reviewed final recordings")
    if len({Path(r["audio"]).resolve() for r in samples}) != len(samples):
        raise ValueError("Duplicate recording path")
    service = SpeechService(args.adapter, local_files_only=True)
    service.load()
    with local_model(args.server, args.gguf, device=args.device) as infer, open(args.results, "x", encoding="utf8") as out:
        for sample in samples:
            row = compare(sample, service, infer)
            row["freeze"] = signature
            row["sample_count"] = len(samples)
            print(json.dumps(row, ensure_ascii=False), file=out, flush=True)


if __name__ == "__main__":
    main()
