"""Make conservative display and speech copies without editing patient input."""

import json
import re
import unicodedata
from pathlib import Path

MAX_TEXT_LENGTH = 600
MAX_SPEECH_LENGTH = MAX_TEXT_LENGTH * 3
ARABIC_LETTER = re.compile(r"[\u0621-\u063a\u0641-\u064a\u066e\u066f\u0671-\u06d3]")
ARABIC_WORD = re.compile(f"(?:{ARABIC_LETTER.pattern}[\u064b-\u0652\u0670]*)+")
VOWEL_MARKS = re.compile(r"[\u064b-\u0652\u0670]")
SPANS = re.compile(r"([^\u064b-\u0652\u0670])([\u064b-\u0652\u0670]*)", re.DOTALL)


def unmarked(text):
    return VOWEL_MARKS.sub("", unicodedata.normalize("NFC", text))


def compatible(source, target):
    """A proposed copy may add marks, but must keep all characters and marks."""
    if unmarked(source) != unmarked(target):
        return False
    before = SPANS.findall(unicodedata.normalize("NFC", source))
    after = SPANS.findall(unicodedata.normalize("NFC", target))
    return all(set(old) <= set(new) for (_, old), (_, new) in zip(before, after, strict=True))


def _load_dictionary():
    data = json.loads(Path(__file__).with_name("palestinian.json").read_text(encoding="utf-8"))
    for entries in data.values():
        for source, target in entries.items():
            if not compatible(source, target):
                raise ValueError("An invalid Palestinian dictionary entry changed the source text.")
    return {group: {unmarked(key): value for key, value in values.items()} for group, values in data.items()}


DICTIONARY = _load_dictionary()


def validate_text(text, max_length=MAX_TEXT_LENGTH):
    if not isinstance(text, str) or len(text) > max_length:
        raise ValueError(f"Expected an Arabic text string of at most {max_length} characters.")
    cleaned = " ".join(text.split())
    if not ARABIC_LETTER.search(cleaned):
        raise ValueError("Expected at least one Arabic letter.")
    return cleaned


def _dictionary_match(group, text):
    candidate = DICTIONARY[group].get(unmarked(text))
    if candidate and unicodedata.normalize("NFC", candidate) == unicodedata.normalize("NFC", text):
        return text
    return candidate if candidate and compatible(text, candidate) else text


# Prefer the longest reviewed expression, including inside combined replies.
PHRASES = re.compile(
    rf"(?<!{ARABIC_LETTER.pattern})(?:"
    + "|".join(map(re.escape, sorted(DICTIONARY["phrases"], key=len, reverse=True)))
    + rf")(?!{ARABIC_LETTER.pattern})"
)


def mark_known_dialect(text):
    if unmarked(text) in DICTIONARY["phrases"]:
        return _dictionary_match("phrases", text)
    # Map bare offsets back to the original, retaining even conflicting manual marks.
    spans = list(SPANS.finditer(text))
    bare = "".join(span[1] for span in spans)
    chunks = []
    end = 0
    for match in PHRASES.finditer(bare):
        start = spans[match.start()].start()
        stop = spans[match.end() - 1].end()
        chunks.append(mark_words(text[end:start]))
        chunks.append(_dictionary_match("phrases", text[start:stop]))
        end = stop
    return "".join(chunks) + mark_words(text[end:])


def mark_words(text):
    return ARABIC_WORD.sub(lambda word: _dictionary_match("words", word[0]), text)


def diacritize_missing(text, disambiguator):
    """Leave ambiguous words unmarked instead of guessing their intended reading."""
    # The missing hamza is unambiguous only in this reviewed food choice.
    text = re.sub(r"^(\s*)بدك مي ولا اكل([؟?]?\s*)$", r"\1بدك مي ولا أكل\2", text)
    if unmarked(text.strip()).startswith(("اسمي ", "اسم المريض ", "اسم المريضة ")):
        return text
    text = mark_known_dialect(text)
    text = re.sub(r"(?<=\d) من (?=\d)", " مِن ", text)
    words = list(ARABIC_WORD.finditer(text))
    if disambiguator is None or all(VOWEL_MARKS.search(word[0]) for word in words):
        return text
    analyses = disambiguator.disambiguate([unmarked(word[0]) for word in words])
    chunks = []
    previous_end = 0
    for word, result in zip(words, analyses, strict=True):
        original = word[0]
        display = original
        if (not VOWEL_MARKS.search(original)
                and original not in {"علم", "بحضر", "أكل", "اكل", "ملك", "ورد", "نور", "محمد", "علي", "حسن"}):
            readings = {
                unicodedata.normalize("NFC", item.analysis.get("diac", original))
                for item in result.analyses
            }
            if len(readings) == 1:
                candidate = readings.pop()
                if compatible(original, candidate) and not re.search(r"[ًٌٍَُِ]$", candidate):
                    display = candidate
        chunks.extend((text[previous_end:word.start()], display))
        previous_end = word.end()
    return "".join(chunks) + text[previous_end:]


PAUSE = re.compile(r"""[\s»”"')\]]*(?:$|[.,!?،؟؛;:…])""")


def speech_copy(display):
    speech = _dictionary_match("speechOnly", display)
    # Preserve the written passive subjunctive, pause on the final consonant.
    speech = re.sub(r"(?<!\w)يُفْهَمَ(?=[.!؟…]|$)", "يُفْهَمْ", speech)

    def pronounce(match):
        word = _dictionary_match("connected", match[0])
        if not PAUSE.match(speech, match.end()):
            return word
        bare = unmarked(word)
        if bare.endswith("ة"):
            return re.sub(r"ة[ًٌٍَُِ]$", "ة", word)
        if bare.endswith(("ا", "ى", "و", "ي")) or word.endswith(("ّ", "ْ")):
            return word
        # Only a reviewed reading can lose a final short vowel. Retain
        # meaningful verb vowels and conflicting manually supplied readings.
        if bare in DICTIONARY["speechWords"]:
            stem = re.sub(r"[ٌٍَُِ]$", "", word)
            target = DICTIONARY["speechWords"][bare]
            if compatible(stem, target):
                return target
        if word.endswith(("ٌ", "ٍ")):
            return word[:-1] if word[-2] == "ّ" else word[:-1] + "ْ"
        return word

    return ARABIC_WORD.sub(pronounce, speech)


def prepare_arabic(original, disambiguator=None, *, reviewed=False):
    validate_text(original)
    display = original if reviewed else diacritize_missing(original, disambiguator)
    speech = speech_copy(display)
    return {"originalText": original, "displayText": display, "speechText": speech}
