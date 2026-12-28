"""Offline routing simulation. No path to confirmation or release."""
import re
import json
import numpy as np
from src.dataset import ROOT
from src.classification.intent_router import _text_guard
from src.preprocessing.text_normalizer import normalize_arabic
from .model import Encoder

BOUNDARY = re.compile(
    r"[؟?،,؛]+|\s+(?:ثم|وكمان|وبعدين|و)\s+|\s+و(?=بد|حاب|محتاج|شو|كيف|كم|قديش|متى|وين|هل|عند|حاس|في|بت|نفس|ممكن|إيش|ايش|لازم|بدنا|بتقدر|منيح|مرتاح)"
)


def clauses(text: str) -> list[str]:
    return [s.strip() for s in BOUNDARY.split(normalize_arabic(text))
            if any(c.isalpha() for c in s)]


class Evidence:
    """Definition similarity is auxiliary evidence, never a probability."""
    def __init__(self, encoder: Encoder) -> None:
        self.encoder = encoder
        definitions = json.loads((ROOT / "config/intents.json").read_text(encoding="utf8"))
        self.labels = [d["intent_name"] for d in definitions]
        self.refs = [encoder([d["arabic_description"], *d["positive_examples"]]) for d in definitions]

    def rank(self, text: str) -> tuple[str, float]:
        v = self.encoder([text])[0]
        scores = [float((ref @ v).max()) for ref in self.refs]
        i, j = np.argsort(scores)[-2:]
        return self.labels[j], scores[j] - scores[i]


def simulate(row: dict, label: str, gap: float, confidence: float, parts: set,
             evidence: Evidence, mode: str, cfg: dict) -> dict:
    result = dict(requires_confirmation=True, allow_response_options=False, checked=False)
    text = normalize_arabic(row.get("text"))
    guard = _text_guard(text)
    route = "clarification"
    if (not any(c.isalpha() for c in text) or len(text) > 2048
            or row.get("input_source") != "text" or row.get("asr_certain", "") != ""):
        return dict(result, route=route)
    if guard:
        route = guard[0]
    elif mode != "legacy" and len(parts - {"OTHER"}) >= 2:
        route = "compound"
    elif label == "OTHER":
        route = "unsupported"
        if mode in ("verify-other", "selective"):
            result["checked"] = True
            try:
                alternative, delta = evidence.rank(text)
                if alternative != "OTHER" or not delta > 0:
                    route = "clarification"
            except Exception:
                route = "clarification"
    elif gap >= cfg["margin"]:
        route = "human_confirmation"
        if mode in ("confidence", "selective") and confidence < cfg["medium"]:
            route = "clarification"
        elif mode == "selective" and confidence < cfg["high"]:
            result["checked"] = True
            try:
                alternative, delta = evidence.rank(text)
                if alternative != label or not delta > 0:
                    route = "clarification"
            except Exception:
                route = "clarification"
    return dict(result, route=route)
