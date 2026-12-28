"""Summarize the most recent completed local run."""
import json
from collections import Counter
from pathlib import Path
import sys
from src.dataset import ROOT, read_csv
from .audit import LOCAL


def report(out: Path) -> str:
    summary = read_csv(out / "comparison.csv")[0]
    header = list(summary[0])
    lines = ["# Provisional development results", "", "| " + " | ".join(header) + " |",
             "|" + "---|" * len(header)]
    for row in summary:
        lines.append("| " + " | ".join([row["name"], *[f"{float(row[k]):.3f}" for k in header[1:]]]) + " |")
    lines += ["", "Times are warm batch milliseconds per input. Bytes exclude E5. Routing uses segments.",
              "Class changes below are F1 deltas against the saved baseline. Zero support scores count as zero in macro averages.", ""]
    for row in summary:
        name = row["name"]
        r = json.loads((out / (name + ".json")).read_text(encoding="utf8"))
        if name == "baseline":
            base = r
        lines += [f"## {name}", "", f"Temperature {r['temperature']:.3f}, unscaled ECE {r['unscaled_ece']:.3f}, unscaled Brier {r['unscaled_brier']:.3f}, clause batch {r['clause_batch_ms']:.1f} ms, fit {r['fit_s']:.2f} s.",
                  "Confirmed annotations " + json.dumps(r["confirmed_only"]), "",
                  " | ".join(f"{k} {v['accuracy']:.2f} ({v['checked']} checks, {v['policy_ms_total']:.1f} ms)" for k,v in r["routes"].items()), ""]
        changes = []
        for label in r["classes"]:
            delta = r["report"][label]["f1-score"] - base["report"][label]["f1-score"]
            if abs(delta) > .0001:
                changes.append(f"{label} {delta:+.3f}")
        lines += [", ".join(changes), ""]
        if name == "baseline":
            lines += [str(r["errors"]), str(r["selective"]), str(r["routes"]["segments"]), ""]
        svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 360">',
               '<path d="M40 20V320H340 M40 320L340 20" stroke="#aaa" fill="none"/>',
               '<text x="120" y="348">Confidence</text><text transform="translate(20 200) rotate(-90)">Accuracy</text>']
        for b in r["reliability"]:
            svg.append(f'<circle cx="{40+300*b["confidence"]}" cy="{320-300*b["accuracy"]}" r="{2+b["n"]**.5}" fill="#167780"><title>n={b["n"]}</title></circle>')
        (out / (name + ".svg")).write_text("".join(svg) + "</svg>")
    return "\n".join(lines)


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv)>1 else max(LOCAL.glob("*/comparison.csv")).parent
    result = report(out)
    (out / "comparison.md").write_text(result, encoding="utf8")
    print(out)
    print(result.split("## word")[0])
