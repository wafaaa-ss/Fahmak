"""Render synthetic pronunciation QA samples into the ignored local cache."""


from time import perf_counter

import soundfile as sf

from .engine import AI_ROOT, Nabra, SAMPLE_RATE


CASES = {
    "needs": [
        "بدي مي", "بِدِّي أَرْتاح.", "بِدِّي أَرُوح عَ الحَمّام",
        "بِدِّي أَحْكِي مَعَ المُمَرِّض", "بدي مي هلق",
    ],
    "pain": [
        "وين بتحس بالوجع؟", "عِنْدِي وَجَع بِصَدْرِي، الْوَجَع شَدِيد، 7 مِن 10",
        "ما في وجع", "قَدَّيْش الوَجَع قَوِيّ؟",
    ],
    "temperature-comfort": [
        "كيف حاسس بالجو؟", "أَنا بَرْدان", "أنا حران", "أنا مش مرتاح.",
        "بِدِّي أَغَيِّر وَضْعِيَّتِي",
    ],
    "negation": [
        "ما بدي أكل هلق، بدي مي.", "مِش بِحاجَة لِلْمُمَرِّض", "أنا مش بردان.",
        "مَا عِنْدِي دَوْخَة",
    ],
    "choice": [
        "بدك مي ولا أكل؟", "بِدَّك نَظّارْتَك وَلا تِلِفُونَك؟",
        "الثنين مع بعض", "ولا واحد", "لَأ.",
    ],
    "combined-clarification": [
        "بدي مي، وبدي آكل", "بِدِّي مَيّ، وَبِدِّي أَرْتاح",
        "مش فاهم السؤال، ممكن تعيده؟", "هيك قصدك؟",
    ],
    "dialect": [
        "شو بدك؟", "أَنا سامِعَك.", "خُذْ وَقْتَك.", "جاهِز نِبَلِّش سَوا؟",
        "الباب مفتوح بس بدي أرتاح", "مرحبا بك في نبرة",
        "سَجِّل السُّؤال أَو اُكْتُبُه، وَأَنا بَحَضِّر خِيارات مُناسِبَة لِيُجِيبَ عَلَيْهَا.",
        "وَيْن بِتْحِسّ بِالوَجَع؟ بعرف انه بالصدر",
        "بُدِّي مَيّ", "علم",
    ],
}


CASES.update({
    "stops": [
        "مَرْحَبًا! أَنا شَمْس.", "أَنا مَعَك، خُذْ وَقْتَك.", "بدي أشرب مي.",
        "بدي أكل.", "بدي الممرض.", "في إشي بيوجعني.", "قديش الوجع؟",
        "الثنين مع بعض.", "ولا واحد.", "مش فاهم السؤال.", "ما عندي وجع.",
        "لأ، بدي أغير الجواب.", "خُذْ وَقْتَكَ", "أَنا مَعَكَ", "شُو بِدَّكَ؟",
        "مِش فاهِم السُّؤالَ", "خُذْ وَقْتَكَ وَفَكِّرْ.", "بِدَّك تِشْرَب مَيّ؟",
    ],
    "formal": ["هَذَا دَوَاءٌ.", "أُرِيدُ مُسَاعَدَةً.", "شُكْرًا.", "قَلَمٌ جَدِيدٌ.", "اقْرَأْ.", "نَعَمْ."],
    "unseen": ["بدك مي ولا اكل؟", "بدك مَيّ ولا أكل هلق؟", "اسمي نور", "محمد", "أنا معك",
               "عندي صعوبة بالتنفس", "عندي غثيان", "وين الوجع هلق؟", "ما بدي مي، بدي أرتاح",
               "بدك بطانية ولا مخدة؟", "بدي مساعدة", "عندي وجع بظهري، ٣ من ١٠", "هل عندك دوخة؟"],
})


def main():
    import argparse
    import json
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=["before", "after"])
    phase = parser.parse_args().phase
    output = AI_ROOT / ".cache" / "nabra" / "review-v2"
    output.mkdir(exist_ok=True, parents=True)
    voice = Nabra()
    # Re-evaluate only the affected cases during phonemizer refinement.
    previous = output / "after.json"
    cache = {}
    if phase == "after" and previous.exists():
        cache = {r["originalText"]: r for r in json.loads(previous.read_text(encoding="utf8"))}
    rows = []
    for category, cases in CASES.items():
        for original in cases:
            start = perf_counter()
            values = voice.prepare(original)
            units = voice.phonemes(values["speechText"])
            old = cache.get(original)
            if (old and old["ipa"] == " / ".join(units)
                    and (output / old["file"]).is_file()
                    and old["file"] == f"after-{len(rows)+1:02}.wav"):
                rows.append({**old, **values})
                continue
            audio = voice.render(units)
            elapsed = perf_counter() - start
            filename = f"{phase}-{len(rows)+1:02}.wav"
            sf.write(output / filename, audio, SAMPLE_RATE, subtype="PCM_16")
            samples, rate = sf.read(output / filename)
            assert rate == SAMPLE_RATE and 0.01 < abs(samples).max() < 0.99
            assert values["originalText"] == original
            rows.append(dict(**values, category=category, file=filename, ipa=" / ".join(units),
                             seconds=round(len(audio)/rate, 3), latency=round(elapsed, 3)))
    (output / f"{phase}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf8")
    print(len(rows), phase, flush=True)
    if phase == "after":
        for speed in (0.85, 0.90, 0.95, 1.0):
            wave = voice.render(voice.phonemes(rows[25]["speechText"]), speed=speed)
            sf.write(output / f"speed-{speed}.wav", wave, SAMPLE_RATE)
            print(speed, len(wave)/SAMPLE_RATE)


if __name__ == "__main__":
    main()
