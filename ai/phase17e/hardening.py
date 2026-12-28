"""Experimental clause analysis. No changes to saved weights or production guards."""
import re
import numpy as np
from phase17d.model import Candidate, Encoder
from phase17d.policy import clauses
from src.classification.intent_router import _text_guard
from src.preprocessing.text_normalizer import normalize_arabic

# Attached conjunction before a request verb or temporal interrogative.
EXTRA = re.compile(r"\s+و(?=(?:[أنبت](?:جيب|طلب|حضر|ساعد|غير|اتصل|تصل|عبي|عطي|رفع|عدل|فتح|سكر|حط)\w*|من\s+(?:أي|اي|متى)|تحتاج\w*|عايز\w*|بدي)\b)")
ALTERNATIVE = re.compile(r"\s(?:ولا|أو|او|أم)\s")
NEGATED = re.compile(r"^(?:لا\s|مش\s|ما\s|مو\s|بلاش\s)")


def split(text: str) -> list[str]:
    text = re.sub(r"\s+و(?=نعسان|جوعان|عطشان|حمام|دوخة|غثيان|بردان|خايف)", " و ", normalize_arabic(text))
    return clauses(EXTRA.sub(" و ", text))


def decide(text: str, pieces: list[str], labels: list[str], hard: bool) -> tuple[bool,bool]:
    guard = _text_guard(normalize_arabic(text))
    distinct = len(set(labels)-{"OTHER"})>=2
    if hard and len(pieces)>1 and not distinct and labels and len(set(labels))==1:
        # Never forward repeated questions as a verified single.
        return False, True
    if hard and len(pieces)==1 and ALTERNATIVE.search(text) and guard:
        return False, True
    if hard and not guard and len(pieces)>1 and any(NEGATED.search(t) for t in pieces):
        return False, True
    if guard:
        return guard[0]=="compound", guard[0]=="clarification"
    return distinct, False


def predict(model: Candidate, text: str, hard: bool = True, encoder: Encoder | None = None) -> dict:
    pieces = split(text) if hard else clauses(text)
    if len(pieces)>12:
        raise ValueError("Too many clauses")
    inputs = [text] + (pieces if len(pieces)>1 else [])
    scores = model.scores(inputs, encoder or Encoder())
    labels = model.model.classes_[scores.argmax(1)].tolist()
    compound, ambiguous = decide(text,pieces,labels[1:],hard)
    return dict(intent=labels[0], parts=labels[1:], compound=compound, ambiguous=ambiguous,
                confidence=float(model.probabilities(scores[:1]).max()),
                margin=float(np.diff(np.sort(scores[0])[-2:])[0]))
