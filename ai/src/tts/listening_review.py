"""Build an offline listening sheet from synthetic cases only."""

import csv
import json
from html import escape
from statistics import median

import soundfile as sf

from .engine import AI_ROOT, SAMPLE_RATE, espeak_text
from .text import DICTIONARY, mark_known_dialect, unmarked

OUTPUT = AI_ROOT / ".cache" / "nabra" / "review-v2"


def notes(row):
    original, display, speech = (row[key] for key in ("originalText", "displayText", "speechText"))
    rules = []
    if unmarked(original) != unmarked(display):
        assert original == "بدك مي ولا اكل؟" and unmarked(display) == "بدك مي ولا أكل؟"
        rules.append("همزة أكل في سؤال الاختيار")
    elif original != display:
        if unmarked(original) in DICTIONARY["phrases"]:
            rules.append("عبارة مُراجَعة")
        elif mark_known_dialect(original) != original:
            rules.append("ضبط سياقي أو معجمي")
        if mark_known_dialect(original) != display:
            rules.append("تحليل محلي أو ضبط العدد")
    else:
        rules.append("إبقاء النص كما ورد")
    assert unmarked(display) == unmarked(speech)
    if speech != display:
        rules.append("ضبط النطق فقط")
    if espeak_text(speech) != speech:
        rules.append("تهيئة الحروف والحركات للمحوّل الصوتي")
    if "؟" in speech or "،" in speech:
        rules.append("نقل الترقيم إلى المحوّل الصوتي")
    limits = ["يلزم تقييم الوضوح والإيقاع بالسماع"]
    if "q" in row["ipa"]:
        limits.append("قد تبقى القاف فصيحة")
    if "ة" in speech:
        limits.append("تحقّق من التاء المربوطة عند الوصل والوقف")
    if "مي" in unmarked(speech).split() or "مَيّ" in speech:
        limits.append("تحقّق من طول الياء في مَيّ")
    if original in {"علم", "محمد", "اسمي نور", "بُدِّي مَيّ"}:
        limits.append("لا يمكن استنتاج القراءة المقصودة من النص وحده")
    return "، ".join(rules), "، ".join(limits)


def player(filename):
    return f'<audio controls preload="none" src="{escape(filename)}"></audio>'


def main():
    before, after = [
        json.loads((OUTPUT / f"{phase}.json").read_text(encoding="utf8"))
        for phase in ("before", "after")
    ]
    html = ['''<!DOCTYPE html><html lang="ar" dir="rtl"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>فاهمك — مراجعة النطق</title>
    <style>body{font:19px/1.8 Tahoma,sans-serif;background:#f2f7f6;color:#153846;margin:auto;padding:4%;max-width:960px}
    article{background:white;border-radius:16px;padding:1em;margin:1em 0}
    section{display:flex;flex-wrap:wrap;gap:16px}audio{display:block;max-width:100%}
    small{color:#446269}strong{color:#006b64}p{margin:.2em 0}</style>
    <h1>فاهمك · مراجعة صوت شَمْس</h1>
    <p>عيّنات تجريبية بصوت واحد. قارن المعنى والوقف ووضوح الحروف وطبيعية اللهجة. لم تُعتمد النتائج بالسماع بعد.</p>
    <h2>سرعة التوليد</h2><section>''']
    for speed in (0.85, 0.9, 0.95, 1.0):
        html.append(f'<div>{speed}× {player(f"speed-{speed}.wav")}</div>')
    html.append("</section>")
    rows = []
    for i, (old, new) in enumerate(zip(before, after, strict=True), 1):
        assert old["originalText"] == new["originalText"]
        for sample in (old, new):
            wave, rate = sf.read(OUTPUT / sample["file"])
            assert rate == SAMPLE_RATE and 0.01 < abs(wave).max() < 0.99
        rules, limits = notes(new)
        rows.append({**new, "before": old["file"], "beforeIPA": old["ipa"],
                     "beforeLatency": old["latency"], "rules": rules, "limits": limits})
        html.append(f'''<article><strong>{i} · {escape(new["originalText"])}</strong>
        <p>العرض — {escape(new["displayText"])}</p><p>النطق — {escape(new["speechText"])}</p>
        <section><div>قبل · {old["latency"]} ث للتوليد {player(old["file"])}</div>
        <div>بعد · {new["latency"]} ث للتوليد {player(new["file"])}</div></section>
        <small>{rules}<br>{limits}</small>
        <details><summary>الرموز الصوتية</summary><div dir="ltr">{escape(old["ipa"])}<br>{escape(new["ipa"])}</div></details></article>''')
    (OUTPUT / "listen.html").write_text("\n".join(html) + "</html>", encoding="utf8")
    with (OUTPUT / "comparison.tsv").open("w", encoding="utf-8-sig", newline="") as report:
        writer = csv.DictWriter(report, fieldnames=list(rows[0]), delimiter="\t")
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows), "pairs, median seconds", median(r["latency"] for r in rows))


if __name__ == "__main__":
    main()
