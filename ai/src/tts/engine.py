"""Run the pinned Oddadmix Nabra checkpoint on CPU without network access."""

import io
import os
import re
from pathlib import Path
from threading import Lock

from .text import ARABIC_WORD, MAX_SPEECH_LENGTH, PAUSE, prepare_arabic, unmarked, validate_text

AI_ROOT = Path(__file__).resolve().parents[2]
MODEL_DIR = AI_ROOT / "models" / "nabra-v0.1"
CAMEL_DATA = AI_ROOT / ".cache" / "nabra" / "camel"
MODEL_ID = "oddadmix/Nabra-82M-v0.1"
MODEL_REVISION = "adf6abf35c46db5f2b08803b5067a12c759b1ee1"
VOICE = "af_msa"
MODEL_FILES = ("config.json", "kokoro_arabic.pth", f"{VOICE}.pt")
SAMPLE_RATE = 24_000
MAX_PHONEMES = 510


def clean_phonemes(ipa):
    # The model card specifies removing internal syllable dots and markers.
    ipa = re.sub(r"(?<=\S)\.(?=\S)", "", ipa)
    return ipa.translate(str.maketrans("", "", "̪ˤ[]{}"))


def espeak_mark_order(text):
    # eSpeak drops short vowels that precede shadda in Unicode NFC order.
    return re.sub(r"([\u064b-\u0650]+)\u0651", "\u0651" + r"\1", text)


ATTACHED_ARTICLES = {
    "بالوجع", "بالصدر", "بالصوت", "بالصور", "بالجو", "بالقعدة", "بالتنفس",
}


def espeak_text(text):
    def connected_article(match):
        word = match[0]
        bare = unmarked(word)
        # These articles already assimilate in eSpeak. Drop only the redundant
        # shadda on the sun letter, retaining e.g. the second one in السمّاعة.
        if bare in {"السؤال", "الثنين", "الرئيسية", "الرسم", "الرسالة", "السماعة", "الضو", "اللي"}:
            word = re.sub(r"^(الْ?.[َُِ]?)ّ", r"\1", word)
        # Explicitly paused feminine ending before a relative clause. eSpeak
        # otherwise inserts /at/ in the reviewed Palestinian welcome line.
        if bare == "الطريقة" and word.endswith("ةْ") and unmarked(text[match.end():]).split(maxsplit=1)[:1] == ["اللي"]:
            return word[:-2] + "هْ"
        if PAUSE.match(text, match.end()):
            # eSpeak otherwise reads a final /at/ and accusative /an/.
            if word.endswith("ة") and "َ" in word:
                return word[:-1] + "هْ"
            if word.endswith("ًا") and bare not in {"مرحبا", "أهلا", "سهلا"}:
                return word[:-2] + "َا"
        # Without an explicit zero vowel eSpeak inserts /a/ even mid-clause.
        if bare in {"بدك", "معك", "عندك", "وقتك", "سامعك", "نظارتك", "تلفونك"} and word.endswith("ك"):
            return word + "ْ"
        if word.endswith("ة") and bare in {"بطانية", "مخدة", "صعوبة", "بحاجة"}:
            following = unmarked(text[match.end():].lstrip()).split(maxsplit=1)
            if following and following[0] in {"ولا", "بالتنفس", "إلها"}:
                return word[:-1] + "هْ"
        if bare[:1] in {"و", "ف"}:
            bare = bare[1:]
        # Spell hamzat al-waṣl explicitly for these reviewed connected readings.
        return word.replace("ال", "ٱل", 1) if bare in ATTACHED_ARTICLES else word

    return espeak_mark_order(ARABIC_WORD.sub(connected_article, text))


def phoneme_chunks(text, phonemize):
    """Split oversized phrases at word boundaries instead of dropping words."""
    for phrase in re.split(r"(?<=[.!؟?؛])\s+", text):
        # eSpeak preserves ASCII pauses but drops Arabic punctuation.
        prompt = espeak_text(phrase).translate(str.maketrans("،؟؛", ",?;"))
        ipa = clean_phonemes(phonemize(prompt)[0])
        if len(ipa) <= MAX_PHONEMES:
            if ipa.strip():
                yield ipa
            continue
        words = phrase.split()
        if len(words) == 1:
            raise ValueError("A single word exceeds the model's phoneme limit.")
        middle = len(words) // 2
        yield from phoneme_chunks(" ".join(words[:middle]), phonemize)
        yield from phoneme_chunks(" ".join(words[middle:]), phonemize)


class Nabra:
    """Share one voice pack, one model and one Arabic front end per process."""

    def __init__(self, model_dir=MODEL_DIR, threads=4):
        missing = [name for name in MODEL_FILES if not (model_dir / name).is_file()]
        if missing:
            raise RuntimeError("Run the documented setup before loading Nabra.")

        os.environ.setdefault("CAMELTOOLS_DATA", str(CAMEL_DATA))
        data_dir = Path(os.environ["CAMELTOOLS_DATA"])
        if not all((data_dir / filename).is_file() for filename in ("catalogue.json", "versions.json")):
            raise RuntimeError("Install CAMeL's MSA diacritizer before starting Nabra.")
        os.environ.setdefault("HF_HOME", str(CAMEL_DATA.parent / "huggingface"))
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"

        import numpy as np
        import torch
        from camel_tools.disambig.mle import MLEDisambiguator
        from kokoro import KModel, KPipeline
        from loguru import logger
        from misaki.espeak import EspeakG2P

        logger.disable("kokoro")  # Its debug output can contain patient phonemes.
        torch.set_num_threads(threads)
        self._torch = torch
        self._np = np
        self._diacritizer = MLEDisambiguator.pretrained("calima-msa-r13", top=3, cache_size=0)
        self._phonemize = EspeakG2P(language="ar")
        self._model = KModel(
            repo_id=MODEL_ID,
            config=str(model_dir / "config.json"),
            model=str(model_dir / "kokoro_arabic.pth"),
            disable_complex=True,
        ).eval().to("cpu")
        # Dedicated embedding slots documented by the Nabra model card.
        self._model.vocab.update({"ʕ": 7, "ħ": 8})
        self._voice = torch.load(
            model_dir / f"{VOICE}.pt", map_location="cpu", weights_only=True
        )
        self._infer = KPipeline.infer
        self._text_lock = Lock()
        self._voice_lock = Lock()

    def prepare(self, text):
        with self._text_lock:
            return prepare_arabic(text, self._diacritizer)

    def phonemes(self, speech_text):
        with self._voice_lock:
            return tuple(phoneme_chunks(validate_text(speech_text, MAX_SPEECH_LENGTH), self._phonemize))

    def render_introduction(self, lines, speed=1.0):
        """One inference with natural punctuation and model-aligned word cues."""
        phrases = [" ".join(self.phonemes(line)) for line in lines]
        ipa = " ".join(phrases)
        if not ipa or len(ipa) > MAX_PHONEMES or any(c not in self._model.vocab for c in ipa):
            raise ValueError("Welcome phonemes must fit one complete model input.")
        with self._voice_lock, self._torch.inference_mode():
            output = self._infer(self._model, ipa, self._voice, speed)
        durations = output.pred_dur.cpu().numpy()
        if len(durations) != len(ipa) + 2:
            raise ValueError("Unexpected welcome alignment")
        # The first and last frames are boundary tokens.
        offsets = durations.cumsum() / durations.sum()
        cues, position = [], 0
        for line, phrase in zip(lines, phrases, strict=True):
            starts = [float(offsets[position + m.start()]) for m in re.finditer(r"\S+", phrase)]
            if len(starts) != len(line.split()):
                raise ValueError("Check word alignment for the welcome copy.")
            cues.append(starts)
            position += len(phrase) + 1
        cues[0][0] = 0
        return self._normalize(output.audio.cpu().numpy()), cues

    def render(self, phonemes, speed=1.0):
        parts = []
        gap = self._np.zeros(int(SAMPLE_RATE * 0.075), dtype=self._np.float32)
        with self._voice_lock, self._torch.inference_mode():
            for ipa in phonemes:
                if parts:
                    parts.append(gap)
                parts.append(self._infer(self._model, ipa, self._voice, speed).audio.cpu().numpy())
        if not parts:
            raise ValueError("No speakable Arabic phonemes were found.")
        return self._normalize(self._np.concatenate(parts))

    def _normalize(self, samples):
        peak = float(self._np.max(self._np.abs(samples)))
        voiced = samples[self._np.abs(samples) > peak * 0.05]
        if not len(voiced):
            raise ValueError("Nabra returned silent audio.")
        rms = float(self._np.sqrt(self._np.mean(voiced**2)))
        return samples * min(0.089 / rms, 0.84 / peak, 2.0)

    def synthesize(self, text):
        return self.render(self.phonemes(self.prepare(text)["speechText"]))

    def wav(self, text, *, prepared=False):
        import soundfile as sf

        buffer = io.BytesIO()
        audio = self.render(self.phonemes(text)) if prepared else self.synthesize(text)
        sf.write(buffer, audio, SAMPLE_RATE, format="WAV", subtype="PCM_16")
        return buffer.getvalue()
