"""Restore the published evaluation CSV using only versioned revision files."""
import argparse
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = Path("data/evaluation/routing_evaluation_v0.4.csv")


def reconstruct(root: Path = ROOT) -> bytes:
    revisions = root / "annotation_revisions"
    release = revisions / "v0.4"
    summary = json.loads((release / "summary.json").read_text(encoding="utf-8"))
    prior = json.loads((revisions / "v0.3/decision.json").read_text(encoding="utf-8"))
    rows = []
    for group in ("approved", "ambiguous", "asr_pending"):
        with (release / f"{group}.csv").open(encoding="utf-8-sig", newline="") as stream:
            rows.extend(csv.DictReader(stream))
    rows.append(dict(prior["accepted_v03"], probable_intents="[]",
                     evidence_status="prior_confirmation", review_source="v0.3/decision.json",
                     reviewer=prior["reviewer"], review_date=prior["date"],
                     transcript_status="not_applicable", uncertainty="",
                     source_rationale=prior["instruction"], review_notes=prior["action"]))
    rows.sort(key=lambda row: row["id"])
    if [row["id"] for row in rows] != [f"B-{i:03}" for i in range(1, 101)]:
        raise ValueError("Missing, duplicate or unexpected evaluation IDs")
    stream = StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\r\n")
    writer.writeheader()
    writer.writerows(rows)
    data = stream.getvalue().encode("utf-8-sig")
    if sha256(data).hexdigest() != summary["sha256"][TARGET.as_posix()]:
        raise ValueError("Reconstructed CSV differs from the published v0.4 checksum")
    return data


def restore(root: Path = ROOT, write: bool = False) -> str:
    data = reconstruct(root)
    path = root / TARGET
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError("Existing CSV differs. No file was changed.")
    elif write:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
    return sha256(data).hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Create the CSV only if absent")
    print(restore(write=parser.parse_args().write))
