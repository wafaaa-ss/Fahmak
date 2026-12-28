"""Run with python -m unittest ai.src.tts.test_tts."""

import json
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest.mock import patch
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from threading import Thread
from types import SimpleNamespace
import unittest

from .engine import clean_phonemes, espeak_mark_order, espeak_text, phoneme_chunks
from .server import SpeechServer
from .text import DICTIONARY, diacritize_missing, prepare_arabic, speech_copy, unmarked, validate_text


class StubDisambiguator:
    def disambiguate(self, words):
        conversions = {"مرحبا": "مَرْحَبًا", "كيف": "كَيْفَ", "دواء": "عِلَاج"}
        return [
            SimpleNamespace(analyses=[SimpleNamespace(analysis={"diac": conversions.get(word, word)})])
            for word in words
        ]


class TextTests(unittest.TestCase):
    def test_contextual_food_choice(self):
        for text in ("بدك مي ولا اكل؟", "بدك مي ولا أكل؟"):
            self.assertEqual(prepare_arabic(text), {
                "originalText": text, "displayText": "بِدَّك مَيّ وَلا أَكِل؟",
                "speechText": "بِدَّك مَيّ وَلا أَكِلْ؟",
            })
        for text in ("اكل", "اسمي نور", "اسم المريض علي", "محمد", "علم"):
            self.assertEqual(prepare_arabic(text, StubDisambiguator())["displayText"], text)

    def test_stops_and_connection(self):
        for source, expected in [
            ("أَنا مَعَكَ، خُذْ وَقْتَكَ", "أَنا مَعَكْ، خُذْ وَقْتَكْ"),
            ("شُو بِدَّكَ؟", "شُو بِدَّكْ؟"),
            ("مِش فاهِم السُّؤالَ", "مِش فاهِم السُّؤالْ"),
            ("خُذْ وَقْتَكَ وَفَكِّرْ.", "خُذْ وَقْتَكَ وَفَكِّرْ."),
            ("بِدَّك مَيّ؟", "بِدَّك مَيّ؟"),
            ("قَلَمٌ جَدِيدٌ.", "قَلَمٌ جَدِيدْ."),
            ("هَذَا دَوَاءٌ.", "هَذَا دَوَاءْ."),
            ("مُساعَدَةً!", "مُساعَدَة!"),
            ("أَنا. مَيّ. لَأ. يَمْشِي. أُرِيدُ.", "أَنا. مَيّ. لَأ. يَمْشِي. أُرِيدُ."),
        ]:
            with self.subTest(source=source):
                self.assertEqual(speech_copy(source), expected)
                self.assertEqual(speech_copy(expected), expected)
                self.assertEqual(unmarked(source), unmarked(expected))
        self.assertEqual(espeak_text("مَخَدَّة؟"), "مَخَدَّهْ؟")
        self.assertEqual(espeak_text("مَخَدَّة المَرِيض"), "مَخَدَّة المَرِيض")

    def test_dictionary_is_stable(self):
        for source in [*DICTIONARY["phrases"], *DICTIONARY["words"]]:
            first = prepare_arabic(source)
            again = prepare_arabic(first["displayText"])
            self.assertEqual(first["displayText"], again["displayText"])
            self.assertEqual(first["speechText"], again["speechText"])
            self.assertEqual(unmarked(first["speechText"]), source)

    def test_reviewed_phrases_inside_replies(self):
        original = "ما بدي مي، وأنا بحضر خيارات. ٢"
        display = prepare_arabic(original)["displayText"]
        self.assertEqual(display, "مَا بِدِّي مَيّ، وَأَنا بَحَضِّر خِيارات. ٢")
        self.assertEqual(prepare_arabic(display)["displayText"], display)
        self.assertEqual(prepare_arabic("بحضرها")["displayText"], "بحضرها")
        self.assertEqual(prepare_arabic("بُدِّي مي.")["displayText"], "بُدِّي مي.")

    def test_welcome_feminine_ending_only_for_reviewed_context(self):
        self.assertEqual(espeak_text("الطَّرِيقَةْ اللِّي").split()[0], "الطَّرِيقَهْ")
        self.assertIn("ةُ", espeak_text("الطَّرِيقَةُ هُنا"))

    def test_welcome_pause_preserves_passive_and_display(self):
        slogan = "لِأَنَّ لِكُلِّ إِنْسَانٍ الْحَقَّ فِي أَنْ يُفْهَمَ."
        result = prepare_arabic(slogan, reviewed=True)
        self.assertEqual(result["originalText"], slogan)
        self.assertEqual(result["displayText"], slogan)
        self.assertEqual(result["speechText"], slogan[:-2] + "ْ.")
        self.assertEqual(prepare_arabic("خُذْ وَقْتَك. أَنا مَعَك.", reviewed=True)["speechText"],
                         "خُذْ وَقْتَكْ. أَنا مَعَكْ.")

    def test_spoken_pauses_only(self):
        text = "هَيْك قَصْدَك؟"
        copy = prepare_arabic(text)
        self.assertEqual(copy["displayText"], text)
        self.assertEqual(copy["speechText"], "هَيْكْ قَصْدَكْ؟")
        self.assertEqual(list(phoneme_chunks("لَأ، هَيْك؟", lambda s: (s,))), ["لَأ, هَيْك?"])

    def test_diacritizer_preserves_marks_punctuation_and_word_choice(self):
        text = "مرحبا، بِدِّي دواء ٢؟"
        self.assertEqual(
            diacritize_missing(text, StubDisambiguator()), "مَرْحَبًا، بِدِّي دواء ٢؟"
        )
        self.assertEqual(diacritize_missing("كِيف؟", None), "كِيف؟")
        self.assertEqual(diacritize_missing("بدي مي هلق", None), "بِدِّي مَيّ هَلَّق")

    def test_input_limits(self):
        for invalid in ("", "Latin only", None, "م" * 601):
            with self.subTest(invalid=type(invalid)), self.assertRaises(ValueError):
                validate_text(invalid)
        self.assertEqual(validate_text(" بِدِّي\nمَيّ "), "بِدِّي مَيّ")

    def test_dialect_and_separate_representations(self):
        self.assertEqual(prepare_arabic("ما في وجع"), {
            "originalText": "ما في وجع",
            "displayText": "مَا فِي وَجَع",
            "speechText": "مَا فِي وَجَعْ",
        })
        self.assertEqual(prepare_arabic("بُدِّي مَيّ")["displayText"], "بُدِّي مَيّ")
        self.assertEqual(prepare_arabic("بحضر خيارات")["speechText"], "بَحَضِّر خِيارات")
        self.assertEqual(prepare_arabic("بحضر")["displayText"], "بحضر")

    def test_ambiguous_choice_is_not_guessed(self):
        model = SimpleNamespace(disambiguate=lambda _: [
            SimpleNamespace(analyses=[
                SimpleNamespace(analysis={"diac": "عَلَم"}),
                SimpleNamespace(analysis={"diac": "عِلْم"}),
            ])
        ])
        self.assertEqual(prepare_arabic("علم", model)["displayText"], "علم")

    def test_long_phrases_split_without_truncation(self):
        words = " ".join(["كلمة"] * 200)
        chunks = list(phoneme_chunks(words, lambda text: (text, None)))
        self.assertEqual(" ".join(chunks), words)
        self.assertTrue(all(len(chunk) <= 510 for chunk in chunks))
        self.assertEqual(clean_phonemes("ʕˤa.ħ̪b."), "ʕaħb.")

    def test_espeak_receives_short_vowels_after_shadda(self):
        self.assertEqual(espeak_mark_order("سَجِّل، بِدَّكْ"), "سَجِّل، بِدَّكْ")
        self.assertEqual(
            list(phoneme_chunks("بَحَضِّر", lambda text: (text, None))),
            ["بَحَضِّر"],
        )
        self.assertEqual(espeak_text("بِالْوَجَعْ وَبِالصَّوْت"), "بِٱلْوَجَعْ وَبِٱلصَّوْت")


class TransportTests(unittest.TestCase):
    def setUp(self):
        self.texts = []

        def render(text):
            self.texts.append(text)
            return b"RIFF-test-WAVE"

        self.server = SpeechServer(SimpleNamespace(wav=render, prepare=prepare_arabic), 0)
        self.thread = Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def post(self, text, origin="http://localhost:5173"):
        return urlopen(Request(
            self.url + "/synthesize",
            data=json.dumps({"text": text}).encode(),
            headers={"Content-Type": "application/json", "Origin": origin},
        ), timeout=5)

    def test_local_wav_and_cors(self):
        with self.post("مَرْحَبًا") as response:
            self.assertEqual(response.headers.get_content_type(), "audio/wav")
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            self.assertEqual(response.headers["Access-Control-Allow-Origin"], "http://localhost:5173")
            self.assertEqual(response.read(), b"RIFF-test-WAVE")
        self.assertEqual(self.texts, ["مَرْحَبًا"])

    def test_concurrent_synthesis_shares_only_live_work(self):
        started, finish, waiting = Event(), Event(), Event()

        def render(text):
            self.texts.append(text)
            started.set()
            self.assertTrue(finish.wait(4))
            return b"audio"

        self.server.engine.wav = render
        with ThreadPoolExecutor(2) as pool:
            first = pool.submit(self.server.render_once, "سُؤال", False)
            self.assertTrue(started.wait(2))
            job = self.server.pending[("سُؤال", False)]
            result = job.result

            def wait_for_result():
                waiting.set()
                return result()

            with patch.object(job, "result", wait_for_result):
                second = pool.submit(self.server.render_once, "سُؤال", False)
                self.assertTrue(waiting.wait(2))
                finish.set()
                self.assertEqual(first.result(), second.result())
        self.assertEqual(self.texts, ["سُؤال"])
        self.assertFalse(self.server.pending)
        self.server.render_once("سُؤال", False)
        self.assertEqual(len(self.texts), 2)

    def test_failed_synthesis_can_recover(self):
        with patch.object(self.server.engine, "wav", side_effect=ValueError):
            with self.assertRaises(ValueError):
                self.server.render_once("مرحبا", False)
        self.assertFalse(self.server.pending)
        self.assertEqual(self.server.render_once("مرحبا", False), b"RIFF-test-WAVE")

    def test_rejects_nonlocal_origins_and_invalid_text(self):
        for text, origin, expected in (
            ("مَرْحَبًا", "https://example.com", 403),
            ("anything", "http://127.0.0.1:5173", 400),
            ("م" * 601, "http://127.0.0.1:5173", 400),
        ):
            with self.assertRaises(HTTPError) as error:
                self.post(text, origin)
            self.assertEqual(error.exception.code, expected)
            error.exception.close()
        self.assertEqual(self.texts, [])

    def test_prepare_does_not_synthesize(self):
        request = Request(
            self.url + "/prepare",
            data=json.dumps({"texts": ["بدي مي", "مرحبا", "invalid"]}).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urlopen(request, timeout=5) as response:
            values = json.load(response)["texts"]
        self.assertEqual(values[0]["displayText"], "بِدِّي مَيّ")
        self.assertEqual(values[1]["originalText"], "مرحبا")
        self.assertIsNone(values[2])
        self.assertEqual(self.texts, [])


if __name__ == "__main__":
    unittest.main()
