"""Training-time Arabic normalization for intent inference."""
import re
import unicodedata


def normalize_arabic(text: object) -> str:
    if not isinstance(text, str):
        return ""
    text = unicodedata.normalize("NFC", text)
    text = re.sub(r"[\u064B-\u0652\u0670]", "", text)
    return " ".join(text.replace("\u0640", "").split())
