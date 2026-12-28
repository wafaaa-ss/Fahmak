"""Offline tests with no third-party imports or artifact deserialization."""
import json
import sys
import unittest
from unittest.mock import Mock, patch

from src.classification import classifier as clf
from src.embeddings import embedding_model as e5
from src.preprocessing.text_normalizer import normalize_arabic


class Matrix(list):
    @property
    def shape(self):
        return len(self), len(self[0])


class TestClassifier(unittest.TestCase):
    def setUp(self):
        self.addCleanup(clf._pipeline.cache_clear)
        self.addCleanup(e5._encoder.cache_clear)
        path = clf.CONFIG_DIR / "intent_classifier_config.json"
        self.config = json.loads(path.read_text(encoding="utf-8"))
        self.labels = self.config["classes"]
        self.model = Mock(classes_=self.labels.copy(), n_features_in_=768,
                          C=1.0, class_weight="balanced")
        self.loader = self.enterContext(patch.object(clf, "_load_model", return_value=self.model))
        self.module = Mock()
        self.enterContext(patch.dict(sys.modules, {"sentence_transformers": self.module}))
        self.encoder = self.module.SentenceTransformer.return_value
        self.encoder.encode.return_value = Matrix([[0.0] * 767 + [1.0]])

    def classify(self, question="وين الوجع؟"):
        result = clf.classify_question(question)
        self.assertIs(result["requires_confirmation"], True)
        json.dumps(result, allow_nan=False)
        return result

    def predict(self, gap, label="PAIN_LOCATION"):
        scores = [-2.0] * 20
        scores[0] = 0.0
        scores[self.labels.index(label)] = gap
        self.model.decision_function.return_value = [scores]
        return self.classify()

    def test_normalization(self):
        self.assertEqual(normalize_arabic("  ا\u0654نـتَ\tمِشْ\nتعبان؟! "), "أنت مش تعبان؟!")
        self.assertEqual(normalize_arabic("هٰذا، ﻻ"), "هذا، ﻻ")

    def test_invalid(self):
        for value in (None, 12, {}, [], "", "  ", "ـَُ"):
            result = self.classify(value)
            self.assertEqual(result["route"], "clarification")
            self.assertIsNone(result["intent"])
            self.assertIsNone(result["margin"])
        self.loader.assert_not_called()
        self.module.SentenceTransformer.assert_not_called()

    def test_embedding_and_reuse(self):
        self.predict(1.5)
        result = self.classify(" وِيـن الوجع؟ ")
        self.assertEqual(result["question"], " وِيـن الوجع؟ ")
        self.assertEqual(result["intent"], "PAIN_LOCATION")
        self.assertEqual(result["margin"], 1.5)
        self.loader.assert_called_once()
        self.module.SentenceTransformer.assert_called_once_with(
            "intfloat/multilingual-e5-base", device="cpu")
        self.encoder.encode.assert_called_with(
            ["query: وين الوجع؟"], normalize_embeddings=True,
            convert_to_numpy=True, show_progress_bar=False)

    def test_threshold(self):
        for gap in (0, 0.089999, 0.09, 0.090001):
            result = self.predict(gap)
            self.assertEqual(result["margin"], gap)
            expected = "classifier_candidate" if gap >= 0.09 else "clarification_or_llm"
            self.assertEqual(result["route"], expected)

    def test_difference(self):
        self.model.decision_function.return_value = [[-3, -1, -1.25] + [-5] * 17]
        self.assertEqual(self.classify()["margin"], 0.25)

    def test_other(self):
        result = self.predict(2, "OTHER")
        self.assertEqual(result["intent"], "OTHER")
        self.assertEqual(result["route"], "clarification_or_llm")

    def test_config(self):
        for key, value in (("embedding_prefix", ""), ("embedding_dimension", 384),
                           ("classes", ["OTHER"] * 20), ("margin_threshold", 0.1),
                           ("requires_confirmation", False)):
            with self.assertRaises(ValueError):
                clf._validate_config({**self.config, key: value})

    def test_model_mismatch(self):
        self.model.n_features_in_ = 384
        self.assertEqual(self.classify()["reason"], "inference_unavailable")
        self.model.n_features_in_ = 768
        self.model.classes_.reverse()
        self.assertEqual(self.classify()["reason"], "inference_unavailable")
        self.encoder.encode.assert_not_called()

    def test_bad_embedding(self):
        self.encoder.encode.return_value = Matrix([[1] * 384])
        self.assertEqual(self.classify()["route"], "clarification")
        self.model.decision_function.assert_not_called()

    def test_loading_failures(self):
        self.loader.side_effect = OSError("private path")
        self.assertEqual(self.classify()["reason"], "inference_unavailable")
        self.loader.side_effect = None
        self.module.SentenceTransformer.side_effect = RuntimeError("offline")
        result = self.classify()
        self.assertEqual(result["route"], "clarification")
        self.assertIsNone(result["intent"])
        self.assertIsNone(result["margin"])

    def test_invalid_scores(self):
        for scores in ([1], [float("nan")] * 20):
            self.model.decision_function.return_value = [scores]
            self.assertEqual(self.classify()["reason"], "inference_unavailable")
