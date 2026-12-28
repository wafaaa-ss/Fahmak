"""Batch and single prediction share this feature path."""
import json
import re
from pathlib import Path

import numpy as np
from scipy.optimize import minimize_scalar
from scipy.sparse import csr_matrix, hstack
from scipy.special import softmax, log_softmax
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.svm import LinearSVC

from src.classification.classifier import _pipeline
from src.embeddings.embedding_model import _encoder
from src.preprocessing.text_normalizer import normalize_arabic


def settings() -> dict:
    cfg = json.loads(Path(__file__).with_name("settings.json").read_text())
    if not 0 < cfg["medium"] < cfg["high"] < 1 or cfg["margin"] <= 0:
        raise ValueError("Invalid policy")
    return cfg


def clean(text: str, mode: str) -> str:
    if not isinstance(text, str) or not text.strip() or len(text) > 2048:
        raise ValueError("Invalid experimental input")
    if mode == "raw":
        return text
    text = normalize_arabic(text)
    if mode == "v1":
        return text
    if mode != "fold":
        raise ValueError(mode)
    text = re.sub("[أإآٱ]", "ا", text).replace("ى", "ي")
    text = re.sub(r"([ء-ي])\1{2,}", r"\1\1", text)
    return " ".join(re.sub(r"[؟?!،,؛.]+", " ", text).split())


class Encoder:
    def __init__(self) -> None:
        self.cache = {}

    def __call__(self, texts: list[str]) -> np.ndarray:
        missing = list(dict.fromkeys(t for t in texts if t not in self.cache))
        if missing:
            cfg, _ = _pipeline()
            x = _encoder(cfg["embedding_model"]).encode(
                [cfg["embedding_prefix"] + t for t in missing], batch_size=32,
                normalize_embeddings=True, show_progress_bar=False, convert_to_numpy=True)
            if x.shape != (len(missing), 768) or not np.isfinite(x).all():
                raise ValueError("Invalid E5 batch")
            self.cache.update(zip(missing, x))
        return np.stack([self.cache[t] for t in texts])


class Candidate:
    def __init__(self, spec: list, seed: int) -> None:
        self.name, self.kind, self.mode, c, balanced, self.weight = spec
        algo = LogisticRegression if self.name == "logistic" else LinearSVC
        self.model = algo(C=c, random_state=seed, class_weight="balanced" if balanced else None)
        self.vectors = [TfidfVectorizer(analyzer=a, ngram_range=n, sublinear_tf=True)
                        for k, a, n in [("w", "word", (1, 2)), ("c", "char_wb", (2, 5))]
                        if k in self.kind]
        self.temperature = 1.

    def features(self, texts: list[str], encoder: Encoder, fit: bool = False):
        texts = [clean(t, self.mode) for t in texts]
        parts = [encoder(texts)] if "e" in self.kind else []
        for v in self.vectors:
            parts.append((v.fit_transform(texts) if fit else v.transform(texts)) * self.weight)
        return parts[0] if len(parts) == 1 else hstack([csr_matrix(p) for p in parts], format="csr")

    def fit(self, train: list, encoder: Encoder) -> None:
        if self.name == "baseline":
            self.model = _pipeline()[1]
            return
        texts = [r["text"] for r in train]
        labels = [r["intent"] for r in train]
        if self.name == "augmented":
            texts += [t.rstrip(" ؟?!") + " !" for t in texts]
            labels *= 2
        self.model.fit(self.features(texts, encoder, True), labels)

    def scores(self, texts: list[str], encoder: Encoder) -> np.ndarray:
        scores = self.model.decision_function(self.features(texts, encoder))
        if not np.isfinite(scores).all():
            raise ValueError("Invalid scores")
        return scores

    def calibrate(self, validation: list, encoder: Encoder) -> None:
        x = self.scores([r["text"] for r in validation], encoder)
        y = [list(self.model.classes_).index(r["intent"]) for r in validation]
        result = minimize_scalar(lambda t: -log_softmax(x / t, axis=1)[np.arange(len(y)), y].mean(),
                                 bounds=(.01, 10), method="bounded")
        if not result.success:
            raise ValueError("Temperature fit failed")
        self.temperature = float(result.x)

    def probabilities(self, scores: np.ndarray) -> np.ndarray:
        return softmax(scores / self.temperature, axis=1)
