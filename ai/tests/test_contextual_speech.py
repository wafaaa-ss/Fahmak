"""Synthetic engineering checks. Model-dependent tests require explicit opt-in."""
import json
import os
import unittest
from unittest.mock import Mock, patch

from src.speech.evaluate import compare, metrics, normalize
from src.speech.evidence import inspect_generation, LIMIT
from src.speech.local_model import local_model
from src.speech.semantic_validation import confirm_question, validate_semantics
from src.speech.speech_service import SpeechService


def evidence(*alternatives):
    return dict(available=True, alternatives=list(alternatives), beam_checked=True,
                uncertain_spans=[{"step": 0}], tokens=[{"step": 0}])


def propose(raw, text, shadow=True):
    callback = Mock(return_value={"decision": "CORRECT", "corrected_text": text})
    return validate_semantics(raw, evidence(text), callback, shadow=shadow)


class MockReview(unittest.TestCase):
    def test_unseen_proposal_preserved_for_review(self):
        raw, new = "ممكن تسكر الشبكا؟", "ممكن تسكر الشباك؟"
        draft = propose(raw, new)
        self.assertEqual(draft["proposed_text"], new)
        self.assertEqual(draft["reason_code"], "lexical_review_required")
        self.assertTrue(draft["edits"])
        self.assertEqual(draft["text"], raw)
        self.assertFalse(draft["can_generate_options"])
        with self.assertRaises(ValueError):
            confirm_question(raw, True, draft=draft)
        self.assertEqual(confirm_question(new, True, draft=draft)["raw_text"], raw)
        self.assertFalse(draft["confirmed"])

    def test_novel_supported_edit_both_modes(self):
        for word in ("بـتستنى", "مـستعجل", "طـالع"):
            raw = f"إنت {word}؟"
            repaired = raw.replace("ـ", "")
            for shadow in (True, False):
                d = propose(raw, repaired, shadow)
                self.assertEqual(d["decision"], "CORRECT")
                self.assertEqual(d["raw_text"], raw)
                self.assertEqual(d["text"], raw if shadow else repaired)
                self.assertEqual(d["corrected_text"], repaired)
                self.assertFalse(d["can_generate_options"])

    def test_unicode_equivalent_hamza(self):
        d = propose("ا\u0654نت جاهز؟", "أنت جاهز؟")
        self.assertEqual(d["decision"], "CORRECT")
        self.assertEqual(propose("انت جاهز؟", "أنت جاهز؟")["decision"], "CLARIFY")

    def test_preserve_dialect(self):
        raw = "  شو بدّك هسّا؟ "
        keep = Mock(return_value=json.dumps(dict(decision="KEEP", corrected_text=raw)))
        d = validate_semantics(raw, evidence(), keep)
        self.assertEqual(d["decision"], "KEEP")
        self.assertEqual(d["text"], raw)
        self.assertEqual(json.loads(keep.call_args.args[1])["transcript"], raw)

    def test_even_beam_supported_changes_are_quarantined(self):
        for raw, text in [
                ("ما أخدت الدوا؟", "أخدت الدوا؟"), ("مش كل يوم", "كل يوم مش"),
                ("باراسيتامول", "إيبوبروفين"), ("٥ مل", "٦ مل"),
                ("حبة", "حبتين"), ("بكرا", "اليوم"), ("إيدك", "رجلك"),
                ("يمين", "يسار"), ("صداع", "سعال"), ("قوي", "خفيف"),
                ("شاي ولا مي؟", "شاي؟"), ("سمر", "سمير"),
                ("وين رايح؟", "إلى أين تذهب؟"), ("وين؟", "متى؟"),
                ("بتحب تروخ عالببت؟", "بتحب تروح عالبيت؟"),
                ("بدك تنام؟", "بدك تنام هلا؟")]:
            with self.subTest(raw=raw):
                d = propose(raw, text, False)
                self.assertEqual(d["decision"], "CLARIFY")
                self.assertEqual(d["corrected_text"], raw)
                self.assertEqual(d["text"], raw)

    def test_model_failure(self):
        for error, reason in [(TimeoutError(), "model_timeout"),
                              (ConnectionError(), "model_unavailable")]:
            d = validate_semantics("نص", evidence(), Mock(side_effect=error))
            self.assertEqual(d["reason_code"], reason)
            self.assertEqual(d["decision"], "CLARIFY")
        self.assertEqual(validate_semantics("نص", evidence(), None)["reason_code"],
                         "model_unavailable")

    def test_invalid_outputs(self):
        for obj in [None, "no", [], {"decision": "KEEP"},
                    '{"decision":"CORRECT","decision":"KEEP","corrected_text":"نص"}',
                    dict(decision="KEEP", corrected_text="جواب"),
                    dict(decision="CORRECT", corrected_text="نص"),
                    dict(decision="KEEP", corrected_text="نص", confirmed=True)]:
            d = validate_semantics("نص", evidence(), Mock(return_value=obj))
            self.assertEqual(d["decision"], "CLARIFY")
            self.assertFalse(d["confirmed"])

    def test_missing_or_truncated(self):
        for ev in [None, {}, dict(evidence(), possible_truncation=True)]:
            cb = Mock()
            self.assertEqual(validate_semantics("نص", ev, cb)["decision"], "CLARIFY")
            cb.assert_not_called()

    def test_unsupported_and_conflicting(self):
        cb = Mock(return_value=dict(decision="CORRECT", corrected_text="نص"))
        self.assertEqual(validate_semantics("نـص", evidence(), cb)["reason_code"],
                         "no_beam_support")
        cb.return_value = dict(decision="KEEP", corrected_text="نص")
        self.assertEqual(validate_semantics("نص", evidence("نقص"), cb)["decision"], "CLARIFY")

    def test_legacy_not_called(self):
        with patch("src.speech.legacy_baseline.suggest_medical_correction") as legacy:
            service = SpeechService()
            with patch.object(service, "transcribe_with_evidence", return_value=("نص", evidence())):
                service.process_audio("x", Mock(return_value=dict(decision="KEEP", corrected_text="نص")))
            legacy.assert_not_called()


class DecoderEvidence(unittest.TestCase):
    def test_generation_diagnostics(self):
        import torch
        processor = Mock()
        processor.tokenizer.eos_token_id = 2
        processor.tokenizer.all_special_ids = [2]
        processor.batch_decode.side_effect = lambda ids, **_: [
            "".join("بن"[int(i)] for i in ids[0] if i != 2)]
        token = torch.tensor([[3., 2., 0.]])
        eos = torch.tensor([[0., 0., 8.]])
        output = Mock(sequences=torch.tensor([[0, 2]]), scores=(token, eos))
        raw, ev = inspect_generation(processor, output)
        self.assertEqual(raw, "ب")
        self.assertEqual(ev["token_probes"], ["ن"])
        self.assertFalse(ev["possible_truncation"])
        output.sequences = torch.tensor([[0] * LIMIT])
        output.scores = (token,) * LIMIT
        self.assertTrue(inspect_generation(processor, output)[1]["possible_truncation"])
        output.scores = (eos,) * LIMIT
        self.assertFalse(inspect_generation(processor, output)[1]["available"])
        output.scores = None
        self.assertFalse(inspect_generation(processor, output)[1]["available"])


class Evaluation(unittest.TestCase):
    def test_normalization_preserves_numbers_and_hamza(self):
        self.assertEqual(normalize("  أَنْتَ؟  ٤  "), "أنت ٤")

    def test_identical_recording_and_reference_isolation(self):
        service = Mock()
        service.transcribe_raw.return_value = "نص"
        service.process_audio.return_value = dict(raw_text="نص", corrected_text="نص",
                                                 decision="KEEP", proposed_text="نص",
                                                 reason_code="unchanged")
        infer = Mock()
        row = compare(dict(id="x", audio="same.wav", reference="مختلف"), service, infer)
        service.transcribe_raw.assert_called_once_with("same.wav")
        service.process_audio.assert_called_once_with("same.wav", infer)
        self.assertEqual([row[k]["text"] for k in "ABC"], ["نص"] * 3)
        row["C"]["review"] = dict(preserved=False, critical_change=True)
        self.assertEqual(metrics([row], "C")["critical_change"], 1)

    def test_denominators(self):
        rows = []
        for i, (raw, text) in enumerate([("غلط", "صح"), ("صح", "صح"), ("صح", "غلط")]):
            rows.append(dict(reference="صح", A=dict(text=raw),
                             C=dict(text=text, decision="CLARIFY" if i == 1 else "CORRECT",
                                    seconds=i+1)))
        m = metrics(rows, "C")
        self.assertEqual(m["samples"], 3)
        self.assertEqual(m["correction_precision"], .5)
        self.assertEqual(m["correction_recall"], 1)
        self.assertEqual(m["raw_wer"], 1/3)
        self.assertEqual(m["clarification"], 1/3)
        self.assertEqual(m["overcorrection"], .5)
        self.assertIsNone(m["semantic_preservation"])
        self.assertEqual(m["p95_s"], 3)

    def test_failure_counted(self):
        service = Mock()
        service.transcribe_raw.side_effect = ValueError()
        row = compare(dict(id="x", audio="missing", reference="شو"), service, None)
        for system in "ABC":
            self.assertEqual(metrics([row], system)["raw_wer"], 1)
            self.assertEqual(metrics([row], system)["counts"]["failures"], 1)


@unittest.skipUnless(os.getenv("FAHMAK_REAL_DEMO"), "requires offline models and audio")
class RealIntegration(unittest.TestCase):
    def test_real_audio(self):
        service = SpeechService(os.environ["FAHMAK_ADAPTER"], True)
        with local_model(os.environ["LLAMA_SERVER"], os.environ["QWEN_GGUF"],
                         device=os.getenv("LLAMA_DEVICE")) as infer:
            d = service.process_audio(os.environ["FAHMAK_REAL_DEMO"], infer)
        self.assertEqual(service.adapter_tensor_count, 160)
        self.assertTrue(d["available_asr_evidence"]["tokens"])
        self.assertIsNotNone(d["proposed_text"])
        self.assertEqual(d["raw_text"], d["text"])
        self.assertFalse(d["can_generate_options"])
