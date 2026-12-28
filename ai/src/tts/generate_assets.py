"""Regenerate the bundled Shams clips, reusing identical pronunciations."""

import argparse
import hashlib
import io
import json
import re
import subprocess
import unicodedata
import shutil
from pathlib import Path
from time import perf_counter

import soundfile as sf

from .engine import AI_ROOT, MODEL_ID, MODEL_REVISION, SAMPLE_RATE, VOICE, Nabra
from .text import prepare_arabic

FRONTEND = AI_ROOT.parent / "frontend"
ASSETS = FRONTEND / "public" / "audio" / "shams"
MANIFEST = FRONTEND / "src" / "data" / "shamsAudio.json"
CATALOG = AI_ROOT / "src" / "tts" / "catalog.mjs"
CLIP_NAME = re.compile(r"[0-9a-f]{20}\.mp3")
STAGE = AI_ROOT / ".cache" / "nabra" / "review-v2" / "candidate"


def validate_clip(path):
    audio, rate = sf.read(path)
    if (hashlib.sha256(path.read_bytes()).hexdigest()[:20] != path.stem
            or rate != SAMPLE_RATE or audio.ndim != 1 or not len(audio)
            or not 0.01 < abs(audio).max() < 1):
        raise ValueError(f"Invalid clip {path}")


def pronunciation_key(phonemes):
    identity = json.dumps([MODEL_REVISION, VOICE, *phonemes], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(identity.encode()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--threads", type=int, choices=range(1, 17), default=4)
    parser.add_argument("--force", action="store_true", help="Re-render all pronunciations.")
    parser.add_argument("--reuse-index", type=Path, default=MANIFEST)
    parser.add_argument("--keep-existing", action="store_true")
    parser.add_argument("--stage-only", action="store_true")
    args = parser.parse_args()

    phrases = json.loads(subprocess.check_output(["node", str(CATALOG)], encoding="utf-8"))
    introduction = json.loads(subprocess.check_output(
        ["node", "--input-type=module", "-e",
         "import { introduction } from './src/data/welcome.js';"
         "console.log(JSON.stringify(introduction))"],
        cwd=FRONTEND, encoding="utf8"))
    lines = [unicodedata.normalize("NFC", line["text"]) for line in introduction]
    readings = {key: unicodedata.normalize("NFC", row["speechText"])
                for key, row in zip(lines, introduction, strict=True) if "speechText" in row}
    previous = json.loads(args.reuse_index.read_text(encoding="utf-8"))
    previous_clips = previous.get("clips", {})
    reusable = {}
    if not args.force and previous.get("revision") == MODEL_REVISION and previous.get("voice") == VOICE:
        for text, key in previous.get("speechKeys", {}).items():
            filename = previous_clips.get(text, "")
            if CLIP_NAME.fullmatch(filename) and (ASSETS / filename).is_file():
                reusable[key] = filename

    STAGE.mkdir(parents=True, exist_ok=True)
    staged = STAGE / "manifest.json"
    if not args.force and staged.exists():
        candidate = json.loads(staged.read_text(encoding="utf8"))
        for text, key in candidate["speechKeys"].items():
            name = candidate["clips"][text]
            if CLIP_NAME.fullmatch(name) and (STAGE / name).is_file():
                reusable.setdefault(key, name)
    clips, keys, speech = {}, {}, {}
    rendered = 0
    start = perf_counter()
    engine = Nabra(threads=args.threads)
    for index, text in enumerate(phrases, 1):
        spoken = prepare_arabic(readings.get(text, text), reviewed=True)["speechText"]
        if spoken != text:
            speech[text] = spoken
        phonemes = engine.phonemes(spoken)
        key = pronunciation_key(phonemes)
        if key not in reusable:
            mp3 = io.BytesIO()
            sf.write(mp3, engine.render(phonemes), SAMPLE_RATE, format="MP3")
            audio = mp3.getvalue()
            filename = hashlib.sha256(audio).hexdigest()[:20] + ".mp3"
            (STAGE / filename).write_bytes(audio)
            reusable[key] = filename
            rendered += 1
        clips[text], keys[text] = reusable[key], key
        if index % 20 == 0:
            print(f"{index}/{len(phrases)} phrases ready", flush=True)

    # Render all sentences in one pass. The model supplies the timing.
    speed = 0.95
    samples, cues = engine.render_introduction(
        [speech.get(line, line) for line in lines], speed=speed)
    stream = io.BytesIO()
    sf.write(stream, samples, SAMPLE_RATE, format="MP3")
    content = stream.getvalue()
    intro = hashlib.sha256(content).hexdigest()[:20] + ".mp3"
    (STAGE / intro).write_bytes(content)
    welcome = {"filename": intro, "speed": speed, "wordStarts": cues}
    for name in set(clips.values()) | {intro}:
        validate_clip((STAGE if (STAGE / name).exists() else ASSETS) / name)
    pending = STAGE / "pending.json"
    pending.write_text(
        json.dumps(
            {"model": MODEL_ID, "revision": MODEL_REVISION, "voice": VOICE,
             "welcome": welcome, "clips": clips, "speechKeys": keys, "speechOverrides": speech},
            ensure_ascii=False, indent=2,
        ) + "\n",
        encoding="utf-8",
    )
    pending.replace(staged)
    if args.stage_only:
        print(f"{len(clips)} phrases, {rendered} renders staged for review.")
        return
    ASSETS.mkdir(parents=True, exist_ok=True)
    for name in set(clips.values()) | {intro}:
        if (STAGE / name).exists():
            shutil.copyfile(STAGE / name, ASSETS / name)
    pending = MANIFEST.with_suffix(".tmp")
    shutil.copyfile(staged, pending)
    pending.replace(MANIFEST)
    old_names = set(previous_clips.values()) - set(clips.values())
    retired = 0
    for filename in ([] if args.keep_existing else old_names):
        if CLIP_NAME.fullmatch(filename) and (ASSETS / filename).is_file():
            (ASSETS / filename).unlink()
            retired += 1
    print(
        f"{len(clips)} phrases, {rendered} renders, {retired} retired files, "
        f"{len(set(clips.values()))} distinct clips in {perf_counter() - start:.2f}s."
    )


if __name__ == "__main__":
    main()
