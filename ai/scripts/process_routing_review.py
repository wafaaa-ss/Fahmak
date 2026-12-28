"""Reconcile the frozen Phase 17B workbooks, then score both annotation versions."""
import csv
import json
from collections import Counter
from io import StringIO

from openpyxl import load_workbook

from scripts import evaluate_routing as ev

BOOKS = ev.ROOT.parent / "outputs/phase17b"
AUDIT = ev.OUT / "routing_17c_review_audit.csv"
PROPOSALS = ev.OUT / "routing_17c_proposals.csv"


def workbook(name):
    book = load_workbook(BOOKS / name, read_only=True)
    try:
        rows = list(book["Review"].iter_rows(min_row=4, values_only=True))
        if len(rows) != 100 or len({r[0] for r in rows}) != 100:
            raise ValueError("Duplicate or missing workbook IDs")
        return {r[0]: r for r in rows}
    finally:
        book.close()


def reconcile(rows, original, assisted):
    revised, audit = [], []
    if set(original) != set(assisted) or set(original) != {r["id"] for r in rows}:
        raise ValueError("Review ID mismatch")
    for row in rows:
        key = row["id"]
        base, review = original[key], assisted[key]
        labels = json.loads(row["expected_intents"])
        quality = "Typed" if not row["asr_error"] else "ASR uncertain / " + row["asr_error"]
        expected = (key, row["text"], row["category"], labels[0] if labels else None,
                    labels[1] if len(labels) > 1 else None, row["expected_route"], quality)
        if base[:7] != expected or review[:7] != expected or base[7] != "pending" or any(base[8:]):
            raise ValueError(f"Original annotation mismatch {key}")
        decision, category, first, second, route, reviewer, note = review[7:]
        tag, rationale = note.split(" — ", 1)
        human = key == "B-060"
        proposed = dict(text=row["text"], category=row["category"],
                        expected_intents=row["expected_intents"], expected_route=row["expected_route"])
        if human:
            if (tag != "Human decision (chat) | correct" or reviewer != "User (chat)"
                    or decision != "correct" or labels != ["OTHER"]
                    or (category, first, second, route) != ("clear", "GENERAL_NEEDS", None, ev.SINGLE)):
                raise ValueError("Missing or inconsistent B-060 confirmation")
            proposed.update(category=category, expected_intents=json.dumps([first]), expected_route=route)
        else:
            action = {"B-030": "correct", "B-074": "discuss"}.get(key, "approved")
            if tag != "AI | " + action or reviewer or decision != "pending":
                raise ValueError(f"Unexpected review provenance {key}")
            if key == "B-030":
                if [first, second] != labels[::-1] or category != "compound" or route != "compound":
                    raise ValueError("Unexpected compound proposal")
                proposed["expected_intents"] = json.dumps([first, second])
            elif any(review[8:12]):
                raise ValueError(f"Unexpected revision {key}")
            elif key == "B-074":
                wording, sep, _ = rationale.split(": ", 1)[1].partition("؟")
                if not sep:
                    raise ValueError("Missing wording proposal")
                proposed["text"] = wording + sep
        updated = dict(row, **proposed, review_status="human_confirmed") if human else row.copy()
        revised.append(updated)
        entry = dict(id=key, review_source="human_chat" if human else "ai_assisted",
                     reviewer=reviewer, recommendation=tag.split(" | ")[1], applied=human,
                     original_status=row["review_status"], review_status=updated["review_status"],
                     rationale=rationale)
        for field, value in proposed.items():
            entry["original_" + field] = row[field]
            entry["proposed_" + field] = value
        audit.append(entry)
    return revised, audit


def publish(path, rows):
    # Repeated runs must not overwrite edits to the cohort or its provenance.
    stream = StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), quoting=csv.QUOTE_ALL)
    writer.writeheader()
    writer.writerows(rows)
    data = stream.getvalue().encode("utf-8-sig")
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError(f"Existing file differs: {path}")
    else:
        with path.open("xb") as target:
            target.write(data)


def main():
    rows, audit = reconcile(ev.cases(), workbook("routing_review.xlsx"),
                            workbook("routing_review_ai_assisted.xlsx"))
    publish(ev.REVISED, rows)
    if ev.cases(ev.REVISED) != rows:
        raise ValueError("Round-trip validation failed")
    publish(AUDIT, audit)
    publish(PROPOSALS, [r for r in audit if not r["applied"] and r["recommendation"] != "approved"])
    comparison = {"status": "provisional", "review": Counter(r["review_status"] for r in rows)}
    for version, path in (("v0.1", ev.DATA), ("v0.2", ev.REVISED)):
        report = ev.run(path, "routing_17c_" + version)
        comparison[version] = {mode: values["overall"] for mode, values in report["modes"].items()}
    (ev.OUT / "routing_17c_comparison.json").write_text(json.dumps(comparison, indent=2) + "\n",
                                                        encoding="utf-8")


if __name__ == "__main__":
    main()
