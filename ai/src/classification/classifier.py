"""Experimental question intent routing. All candidates require confirmation."""
import json
from functools import lru_cache
from math import isfinite

from ..embeddings.embedding_model import embed_question
from ..preprocessing.text_normalizer import normalize_arabic
from ..utils.paths import AI_ROOT, MODELS_DIR

CONFIG_DIR = AI_ROOT / "config"
MODEL_PATH = MODELS_DIR / "intent_classifier" / "intent_classifier.joblib"


def _validate_config(config):
    expected = {
        "embedding_model": "intfloat/multilingual-e5-base",
        "embedding_dimension": 768,
        "embedding_prefix": "query: ",
        "normalize_embeddings": True,
        "classifier": "LinearSVC",
        "C": 1.0,
        "class_weight": "balanced",
        "margin_threshold": 0.09,
        "preprocessing_version": "arabic_normalization_v1",
        "requires_confirmation": True,
    }
    for key, value in expected.items():
        if type(config[key]) is not type(value) or config[key] != value:
            raise ValueError(f"Unsupported classifier setting: {key}")
    intents = json.loads((CONFIG_DIR / "intents.json").read_text(encoding="utf-8"))
    labels = config["classes"]
    if len(labels) != 20 or set(labels) != {item["intent_name"] for item in intents}:
        raise ValueError("Invalid intent vocabulary")


def _load_model():
    import joblib
    from sklearn.svm import LinearSVC

    model = joblib.load(MODEL_PATH)
    if not isinstance(model, LinearSVC):
        raise ValueError("Expected LinearSVC")
    return model


@lru_cache(maxsize=1)
def _pipeline():
    path = CONFIG_DIR / "intent_classifier_config.json"
    config = json.loads(path.read_text(encoding="utf-8"))
    _validate_config(config)
    model = _load_model()
    if (list(model.classes_) != config["classes"]
            or model.n_features_in_ != config["embedding_dimension"]
            or model.C != config["C"]
            or model.class_weight != config["class_weight"]):
        raise ValueError("Classifier and configuration disagree")
    return config, model


def classify_question(question: object) -> dict:
    """Return a provisional intent or request clarification on failure."""
    text = normalize_arabic(question)
    result = {
        "question": question if isinstance(question, str) else "",
        "intent": None,
        "margin": None,
        "route": "clarification",
        "requires_confirmation": True,
        "reason": "invalid_input",
    }
    if not text:
        return result

    try:
        config, model = _pipeline()
        features = embed_question(text, config)
        scores, = model.decision_function(features)
        scores = [float(score) for score in scores]
        if len(scores) != len(config["classes"]) or not all(map(isfinite, scores)):
            raise ValueError("Invalid classifier scores")
        best, second = sorted(range(len(scores)), key=scores.__getitem__, reverse=True)[:2]
        margin = scores[best] - scores[second]
        if not isfinite(margin):
            raise ValueError("Invalid margin")
    except Exception:
        # Runtime loaders can raise backend-specific errors. Never expose input or paths.
        return dict(result, reason="inference_unavailable")

    intent = config["classes"][best]
    route = "clarification_or_llm"
    if intent == "OTHER":
        reason = "other_intent"
    elif margin < config["margin_threshold"]:
        reason = "low_margin"
    else:
        route, reason = "classifier_candidate", "threshold_met"
    return dict(result, intent=intent, margin=margin, route=route, reason=reason)
