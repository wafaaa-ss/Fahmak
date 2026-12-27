import unittest
import os
import tempfile
import wave
from pathlib import Path
import subprocess
from unittest.mock import patch, Mock
from src.speech.speech_service import SpeechService, decode_audio
from src.speech.medical_correction import suggest_medical_correction, decide_correction
from src.speech.semantic_validation import validate_semantics, confirm_question

class SpeechLogicTests(unittest.TestCase):
    def test_drug(self):
        r = decide_correction(suggest_medical_correction("أخدت ألويتك الصبح ولا لسه؟"))
        self.assertEqual(r["text"], "أخدت أدويتك الصبح ولا لسه؟")
        self.assertFalse(r["can_generate_options"])

    def test_anxiety(self):
        r = decide_correction(suggest_medical_correction("بتحس حالك كلكان؟"))
        self.assertEqual(r["text"], "بتحس حالك قلقان؟")

    def test_no_match(self):
        r = decide_correction(suggest_medical_correction("بدك أساعدك تروح الحمام؟"))
        self.assertEqual(r["decision"], "NO_KNOWN_CORRECTION")

    def test_ambiguity(self):
        r = decide_correction(suggest_medical_correction("وين بتحس بالرجعة هلا؟"))
        self.assertEqual(r["text"], r["raw_text"])
        self.assertEqual(r["decision"], "CLARIFY")

    def test_llm_failure(self):
        r = validate_semantics("نص غير مفهوم", [], lambda *_: "not JSON")
        self.assertEqual(r["decision"], "CLARIFY")

    def test_keep_preserves(self):
        r = validate_semantics("بدك مي؟", [], lambda *_: {"decision":"KEEP","corrected_text":"بدك عصير؟"})
        self.assertEqual(r["text"], "بدك مي؟")

    def test_confirmation(self):
        with self.assertRaises(ValueError):
            confirm_question("بدك مي؟", False)
        self.assertTrue(confirm_question("بدك مي؟", True)["can_generate_options"])

class SpeechServiceTests(unittest.TestCase):
    def draft(self, raw, callback=None):
        service = SpeechService(local_files_only=True)
        with patch.object(service, "transcribe_raw", return_value=raw):
            draft = service.process_audio("local.wav", callback)
        self.assertEqual(draft["raw_text"], raw)
        self.assertTrue(draft["requires_confirmation"])
        self.assertFalse(draft["confirmed"])
        self.assertFalse(draft["can_generate_options"])
        return draft

    def test_medical_suggestions(self):
        for raw, expected in [
            ("حاسس بمدوخة؟", "حاسس بدوخة؟"),
            ("أحسن ولا أسود؟", "أحسن ولا أسوأ؟"),
            ("جعان ولا مش حابب تبكي؟", "جعان ولا مش حابب توكل؟"),
        ]:
            with self.subTest(raw=raw):
                self.assertEqual(self.draft(raw)["suggestions"], [expected])
        self.assertFalse(self.draft("أخدت ألويتكم؟")["suggestions"])

    def test_ambiguous_or_empty_cannot_be_overridden(self):
        callback = Mock()
        for raw in ["", "وين بتحس بالرجعة؟", "حاسس بمدوخة؟ بتحس حالك كلكان؟"]:
            draft = self.draft(raw, callback)
            self.assertEqual(draft["decision"], "CLARIFY")
            self.assertEqual(draft["text"], raw)
        callback.assert_not_called()

    def test_reject_invented_dose(self):
        raw = "ما أخدت الدوا؟"
        draft = self.draft(raw, lambda *_: {"decision": "CORRECT",
                                           "corrected_text": "أخدت حبتين؟"})
        self.assertEqual(draft["text"], raw)
        self.assertEqual(draft["decision"], "CLARIFY")

    def test_callback_candidate_stays_draft(self):
        draft = self.draft("حاسس بمدوخة؟", lambda *_:
                           '{"decision":"CORRECT","corrected_text":"حاسس بدوخة؟"}')
        self.assertEqual(draft["decision"], "CORRECT")

    def test_strict_confirmation(self):
        for text, flag in [(" ", True), (None, True), ("سؤال", 1), ("سؤال", "true")]:
            with self.assertRaises(ValueError):
                confirm_question(text, flag)

    def test_review_preserves_original(self):
        draft = self.draft("وين بتحس بالرجعة؟")
        with self.assertRaises(ValueError):
            confirm_question(draft["text"], True, draft=draft)
        final = confirm_question("وين بتحس بالوجع؟", True, draft=draft)
        self.assertEqual(final["raw_text"], draft["raw_text"])
        self.assertTrue(final["can_generate_options"])
        self.assertFalse(draft["can_generate_options"])

    @patch("src.speech.speech_service.shutil.which", return_value="ffmpeg")
    @patch("src.speech.speech_service.subprocess.run")
    def test_decode_limits(self, run, which):
        path = Path(__file__)
        for size in [0, 480001 * 4]:
            run.return_value.stdout = bytes(size)
            with self.assertRaises(ValueError):
                decode_audio(path)
        run.return_value.stdout = bytes(480000 * 4)
        self.assertEqual(len(decode_audio(path)), 480000 * 4)
        run.side_effect = subprocess.TimeoutExpired("ffmpeg", 60)
        with self.assertRaises(TimeoutError):
            decode_audio(path)
        run.side_effect = subprocess.CalledProcessError(1, "ffmpeg")
        with self.assertRaises(ValueError):
            decode_audio(path)


class LocalSpeechTests(unittest.TestCase):
    def test_ffmpeg_resampling(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "input.wav"
            with wave.open(str(path), "wb") as audio:
                audio.setparams((2, 2, 8000, 0, "NONE", ""))
                audio.writeframes(bytes(8000 * 4))
            self.assertEqual(len(decode_audio(path)), 16000 * 4)

    def test_incomplete_adapter_fails_before_download(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(FileNotFoundError, "adapter_config"):
                SpeechService(folder).load()

    @unittest.skipUnless(os.getenv("FAHMAK_VERIFY_MODEL") == "1", "requires cached base")
    def test_installed_model(self):
        service = SpeechService(local_files_only=True)
        service.load()
        self.assertEqual(service.adapter_tensor_count, 160)
        if os.getenv("FAHMAK_TEST_AUDIO"):
            draft = service.process_audio(os.environ["FAHMAK_TEST_AUDIO"])
            self.assertTrue(draft["raw_text"].strip())
            self.assertFalse(draft["can_generate_options"])
            self.assertTrue(draft["requires_confirmation"])


if __name__ == "__main__":
    unittest.main()
