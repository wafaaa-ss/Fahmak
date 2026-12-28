"""Offline checks only. No real classifier, speech or provider."""
import hashlib
from io import BytesIO
import wave
import time
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from ai.src.classification import intent_router
from ai.src.llm.service import Draft
from backend import main, policy, runtime

URL = "/api/v1/responses/generate"
CHOICE = "بتفضل مية عادية أو مية فاترة؟"


@pytest.fixture
def api(monkeypatch):
    prediction = dict(intent="WATER_REQUEST", margin=0.25, route="classifier_candidate")
    classify = MagicMock(return_value=prediction)
    monkeypatch.setattr(intent_router, "classify_question", classify)
    monkeypatch.setattr(main, "FIXTURES", False)
    monkeypatch.setattr(main, "REVIEW", True)
    monkeypatch.setattr(policy, "remaining", 10)
    factory = MagicMock()
    monkeypatch.setattr(policy, "Generator", factory)
    monkeypatch.setattr(main, "pending", {})
    monkeypatch.setattr(main.reviews, "configured", True)
    monkeypatch.setattr(main.reviews, "queue", {})
    with TestClient(main.app) as client:
        yield client, classify, factory


def test_confirmation_and_health(api):
    client, classify, factory = api
    assert client.post(URL, json={"question": CHOICE}).json()["reason"] == "confirm_question"
    info = client.get("/health").json()
    assert info["azure_connectivity"] == "unverified" and info["process_available"]
    assert not any(info[k] for k in ("classifier_loaded", "whisper_loaded", "e5_loaded"))
    classify.assert_not_called()
    factory.assert_not_called()


@pytest.mark.parametrize("text", ["بدك مي باردة ولا باردة؟", "بدك مي ولا دوا؟",
    "شو العلاج المناسب؟", "بدك إياها؟", CHOICE + " بدك تنام؟", "مش " + CHOICE])
def test_reject_even_with_water_candidate(api, text):
    client, _, factory = api
    result = client.post(URL, json=dict(question=text, confirmed=True)).json()
    assert result["status"] == "clarification_required" and result["original_question"] == text
    assert not result["allow_response_options"]
    factory.assert_not_called()


def test_routes(api):
    client, classify, factory = api
    body = dict(question=CHOICE, confirmed=True)
    assert client.post(URL, json=body | {"generation_approved": True}).status_code == 422
    assert client.post(URL, json=body | {"question": "بدك تشرب مي؟"}).json()["allow_response_options"]
    classify.return_value.update(intent="OTHER", route="clarification_or_llm", reason="other_intent")
    disputed = client.post(URL, json=body).json()
    assert disputed["status"] == "clarification_required" and not disputed["allow_response_options"]
    assert disputed["reason"] == "verifier_disagreement"
    classify.return_value.update(route="classifier_candidate", reason="threshold_met")
    classify.return_value.update(intent="TEMPERATURE_FEELING")
    assert client.post(URL, json=body).json()["reason"] == "verifier_disagreement"
    classify.return_value.update(route="clarification", reason="low_margin", intent="WATER_REQUEST")
    assert client.post(URL, json=body).json()["failure_stage"] == "routing"
    factory.assert_not_called()


@pytest.mark.parametrize("error,stage", [("timeout", "azure"), ("invalid_schema", "validation"),
                                        ("rate_limited", "azure"), (None, "validation")])
def test_failure_boundary(api, error, stage):
    client, _, factory = api
    generate = factory.return_value.__enter__.return_value.generate
    generate.return_value = (Draft("technical_error", error=error) if error else
                             Draft("success", "multiple_choice", ("أ", "ب"), question=CHOICE))
    result = client.post(URL, json=dict(question=CHOICE, confirmed=True)).json()
    assert result["failure_stage"] == stage and not result["options"]
    assert generate.call_args.kwargs["expected"] == policy.TrustedExpectations(CHOICE, "single_choice")


REVIEW = "/api/v1/transcripts/review"
WATER = "بدك تشرب مي؟"


def issue(client, raw=WATER, **extra):
    ident = "a" * 32
    client.cookies.set("fahmak_review", "local")
    draft = dict(raw_text=raw, text=raw, decision="NO_KNOWN_CORRECTION") | extra
    main.pending[ident] = main.PendingTranscript(
        time.monotonic() + 300, hashlib.sha256(b"local").digest(), draft)
    return ident


def review(client, ident, text, action="confirm"):
    result = client.post(REVIEW, json=dict(draft_id=ident, text=text, action=action))
    assert result.status_code == 200 and result.headers["cache-control"] == "no-store"
    assert result.json()["draft_id"] != ident
    return result.json()


def send(client, ident, text, confirmed=True):
    return client.post(URL, json=dict(question=text, confirmed=confirmed, draft_id=ident))


def test_reconfirm_bound_revision(api):
    client, classify, factory = api
    raw = "بدك إياها"
    ident = issue(client, raw)
    first = review(client, ident, raw)["draft_id"]
    result = send(client, first, raw).json()
    assert result["original_question"] == raw and result["reason"] == "verifier_ambiguous"
    assert send(client, first, raw).status_code == 409
    retry = review(client, result["draft_id"], raw)
    assert retry["review_status"] == "correction_required"
    assert send(client, retry["draft_id"], WATER).json()["reason"] == "transcript_review_required"
    revised = review(client, retry["draft_id"], WATER)
    assert revised["review_status"] == "confirmed_corrected"
    assert main.pending[revised["draft_id"]].draft["raw_text"] == raw
    assert not send(client, revised["draft_id"], WATER, False).json()["allow_response_options"]
    assert send(client, revised["draft_id"], WATER).json()["allow_response_options"]
    assert send(client, revised["draft_id"], WATER).status_code == 409
    assert classify.call_count == 2
    factory.assert_not_called()


def test_low_memory_cleanup(monkeypatch):
    monkeypatch.setattr(runtime, "LOW_MEMORY", True)
    encoder, pipeline, service = MagicMock(), MagicMock(), MagicMock()
    monkeypatch.setattr(runtime, "_encoder", encoder)
    monkeypatch.setattr(runtime, "_pipeline", pipeline)
    service.process_audio.side_effect = ValueError
    with pytest.raises(ValueError):
        runtime.transcribe(service, None)
    encoder.cache_clear.assert_called_once()
    pipeline.cache_clear.assert_called_once()
    assert service._model is service._processor is None


def test_no_review_capacity(api, monkeypatch):
    client, _, factory = api
    monkeypatch.setattr(main.reviews, "configured", False)
    assert client.get("/health").json()["dynamic_generation"] == "disabled"
    result = client.post(URL, json=dict(question=CHOICE, confirmed=True)).json()
    assert result["failure_stage"] == "eligibility"
    factory.assert_not_called()


@pytest.mark.parametrize("quality", [None, True, False, "true", 1])
def test_confirmation_is_not_asr_evidence(api, quality):
    client, classify, factory = api
    ident = issue(client, **({} if quality is None else {"asr_certain": quality}))
    assert send(client, ident, WATER).json()["reason"] == "transcript_review_required"
    assert send(client, ident, CHOICE).json()["reason"] == "transcript_review_required"
    body = dict(draft_id=ident, text=WATER, action="confirm")
    assert client.post(REVIEW, json=body | {"asr_certain": True}).status_code == 422
    assert client.post(URL, json=dict(question=WATER, draft_id=ident, confirmed=True,
                                      asr_certain=True)).status_code == 422
    classify.assert_not_called()
    factory.assert_not_called()


def test_unchanged_and_session_binding(api):
    client, classify, factory = api
    ident = issue(client)
    original = main.pending[ident]
    body = dict(draft_id=ident, text=WATER, action="confirm")
    with TestClient(main.app) as other:
        assert other.post(REVIEW, json=body).status_code == 409
        receipt = review(client, ident, WATER)
        assert receipt["review_status"] == "confirmed_unchanged"
        current = receipt["draft_id"]
        saved = main.pending[current]
        assert saved.expires == original.expires and saved.draft == original.draft
        assert "asr_certain" not in saved.draft and saved.reviewed_text == WATER
        assert other.post(REVIEW, json=body | {"draft_id": current}).status_code == 409
        assert send(other, current, WATER).status_code == 409
    assert client.post(REVIEW, json=body).status_code == 409
    assert send(client, ident, WATER).status_code == 409
    classify.assert_not_called()
    assert send(client, current, WATER).json()["allow_response_options"]
    assert send(client, current, WATER).status_code == 409
    classify.assert_called_once_with(WATER)
    factory.assert_not_called()


def test_changed_text_invalidates_review(api):
    client, classify, factory = api
    ident = review(client, issue(client), WATER)["draft_id"]
    for text in [WATER + " ", WATER]:
        assert send(client, ident, text).json()["reason"] == "transcript_review_required"
    classify.assert_not_called()
    updated = review(client, ident, WATER + " ")
    assert send(client, updated["draft_id"], WATER + " ").json()["allow_response_options"]
    classify.assert_called_once_with(WATER + " ")
    factory.assert_not_called()


@pytest.mark.parametrize("action", ["reject", "uncertain"])
def test_reject_then_correct(api, action):
    client, classify, factory = api
    ident = review(client, issue(client), WATER, action)["draft_id"]
    retry = review(client, ident, WATER.rstrip("؟"))
    assert retry["review_status"] == "correction_required" and retry["reviewed_text"] is None
    assert not send(client, retry["draft_id"], WATER).json()["allow_response_options"]
    classify.assert_not_called()
    classify.return_value.update(intent="TEMPERATURE_FEELING")
    corrected = review(client, retry["draft_id"], CHOICE)
    assert send(client, corrected["draft_id"], CHOICE).json()["reason"] == "verifier_disagreement"
    factory.assert_not_called()


@pytest.mark.parametrize("flags", [dict(decision="CLARIFY"), dict(ambiguous=True), dict(asr_certain=False)])
def test_uncertain_asr_requires_correction(api, flags):
    client, classify, factory = api
    receipt = review(client, issue(client, **flags), WATER)
    assert receipt["review_status"] == "correction_required"
    assert not send(client, receipt["draft_id"], WATER).json()["allow_response_options"]
    classify.assert_not_called()
    factory.assert_not_called()


def test_expired_review(api, monkeypatch):
    client, classify, factory = api
    ident = review(client, issue(client), WATER)["draft_id"]
    monkeypatch.setattr(main, "time", MagicMock(monotonic=lambda: main.pending[ident].expires))
    assert send(client, ident, WATER).status_code == 409
    assert client.post(REVIEW, json=dict(draft_id=ident, text=WATER, action="confirm")).status_code == 409
    classify.assert_not_called()
    factory.assert_not_called()


def test_reviewed_suggestion_still_requires_option_review(api):
    client, _, factory = api
    ident = issue(client, "raw", text=CHOICE, decision="CORRECTION_SUGGESTED")
    assert send(client, ident, CHOICE).json()["reason"] == "transcript_review_required"
    receipt = review(client, ident, CHOICE)
    saved = main.pending[receipt["draft_id"]]
    assert saved.draft["raw_text"] == "raw" and saved.reviewed_text == CHOICE
    generate = factory.return_value.__enter__.return_value.generate
    generate.return_value = Draft("success", "single_choice", ("أ", "ب"), question=CHOICE)
    out = send(client, receipt["draft_id"], CHOICE).json()
    assert out["reason"] == "pending_human_review" and not out["allow_response_options"]
    assert not out["options"] and main.reviews.queue[out["review_id"]].question == CHOICE
    assert generate.call_args.kwargs["expected"] == policy.TrustedExpectations(CHOICE, "single_choice")


def test_low_margin_requires_independent_agreement(api):
    client, classify, factory = api
    classify.return_value.update(intent="PAIN_LOCATION", margin=0.046988,
                                 route="clarification_or_llm", reason="low_margin")
    body = dict(question="وين بتحس بوجع؟", confirmed=True)
    result = client.post(URL, json=body).json()
    assert result["allow_response_options"] and result["response_type"] == "multiple_choice"
    assert result["options"] == list(policy.LIBRARY[body["question"]][2])
    classify.return_value.update(intent="WATER_REQUEST")
    assert client.post(URL, json=body).json()["reason"] == "verifier_disagreement"
    factory.assert_not_called()


def test_audio_endpoint_to_reviewed_text(api, monkeypatch):
    client, classify, factory = api
    adapter = MagicMock()
    monkeypatch.setattr(main, "ADAPTER", adapter)
    mock_asr = MagicMock(return_value=dict(raw_text=WATER, text=WATER, decision="NO_KNOWN_CORRECTION"))
    monkeypatch.setattr(runtime, "transcribe", mock_asr)
    recording = BytesIO()
    with wave.open(recording, "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        wav.writeframes(b"\x01\x00" * 1600)
    response = client.post("/api/v1/transcribe", files={"audio": ("test.wav", recording.getvalue())})
    assert response.status_code == 200
    assert "HttpOnly" in response.headers["set-cookie"]
    draft = response.json()
    assert draft["review_status"] == "unreviewed" and draft["requires_confirmation"]
    reviewed = review(client, draft["draft_id"], draft["text"])
    classify.assert_not_called()
    result = send(client, reviewed["draft_id"], reviewed["reviewed_text"]).json()
    assert result["status"] == "success" and result["allow_response_options"]
    classify.assert_called_once_with(WATER)
    factory.assert_not_called()



@pytest.mark.parametrize("text,intent", [
    ("بدك مي", "WATER_REQUEST"), ("حابة تشربي مية؟", "WATER_REQUEST"),
    ("وين بتحسي بالألم؟", "PAIN_LOCATION"), ("وين بوجعك؟", "PAIN_LOCATION"),
    ("بتتوجع؟", "PAIN_PRESENCE"), ("حاسسة بالبرد؟", "TEMPERATURE_FEELING"),
    ("بتحب تنام؟", "SLEEP_REQUEST"),
])
def test_local_forms_require_agreement(api, text, intent):
    client, classify, factory = api
    body = dict(question=text, confirmed=True)
    classify.return_value.update(intent=intent)
    result = client.post(URL, json=body).json()
    assert result["allow_response_options"] and result["reason"] == "demo_library"
    assert result["options"] == list(policy.library_entry(text)[2])
    classify.return_value.update(intent="FOOD_REQUEST")
    blocked = client.post(URL, json=body).json()
    assert blocked["reason"] == "verifier_disagreement" and not blocked["options"]
    factory.assert_not_called()


@pytest.mark.parametrize("text", ["مش بردان؟", "ما بدك مي؟", "بدك مي ولا تنام؟",
                                  "عطشان؟", "تعبان؟", "بدك ترتاح؟"])
def test_no_unsafe_polar_match(api, text):
    client, _, factory = api
    result = client.post(URL, json=dict(question=text, confirmed=True)).json()
    assert not result["allow_response_options"] and not result["options"]
    factory.assert_not_called()


def test_preview_has_no_review_authority(api, monkeypatch):
    client, classify, factory = api
    monkeypatch.setattr(main, "ADAPTER", MagicMock())
    monkeypatch.setattr(runtime, "LOW_MEMORY", False)
    decoder = MagicMock(return_value=WATER)
    monkeypatch.setattr(main.speech, "transcribe_raw", decoder)
    for seconds in (2, 11):
        recording = BytesIO()
        with wave.open(recording, "wb") as wav:
            wav.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
            wav.writeframes(b"\x01\x00" * 16000 * seconds)
        response = client.post("/api/v1/transcribe/preview",
                               files={"audio": ("window.wav", recording.getvalue())})
        if seconds == 2:
            assert response.json() == {"text": WATER}
            assert response.headers["cache-control"] == "no-store"
        else:
            assert response.status_code == 422
        assert "set-cookie" not in response.headers
        assert not main.pending
    decoder.assert_called_once()
    classify.assert_not_called()
    factory.assert_not_called()


@pytest.mark.parametrize("q,intent,kind", [
    ("وين الوجع؟", "PAIN_LOCATION", "multiple_choice"),
    ("حاسس بالبرد ولا الحر؟", "TEMPERATURE_FEELING", "single_choice"),
    ("حاسّة بالحر أو البرد؟", "TEMPERATURE_FEELING", "single_choice"),
])
def test_polish_library(api, q, intent, kind):
    client, classify, factory = api
    classify.return_value.update(intent=intent)
    reply = client.post(URL, json=dict(question=q, confirmed=True)).json()
    assert reply["allow_response_options"] and reply["response_type"] == kind
    assert len(reply["options"]) == (4 if intent == "PAIN_LOCATION" else 2)
    factory.assert_not_called()


@pytest.mark.parametrize("q,intent,kind", [
    ("شو محتاج هسا؟", "GENERAL_NEEDS", "multiple_choice"),
    ("كيف بقدر أساعدك؟", "GENERAL_NEEDS", "multiple_choice"),
    ("بدك مساعدة لتروح عالحمام؟", "TOILET_REQUEST", "single_choice"),
])
def test_polish_expectations(api, q, intent, kind):
    client, classify, factory = api
    classify.return_value.update(intent=intent)
    generate = factory.return_value.__enter__.return_value.generate
    generate.return_value = Draft("technical_error", error="timeout")
    reply = client.post(URL, json=dict(question=q, confirmed=True)).json()
    assert not reply["allow_response_options"]
    assert generate.call_args.kwargs["expected"] == policy.TrustedExpectations(q, kind)


@pytest.mark.parametrize("q", ["تعبان", "بدك ترتاح؟", "بدك مي ولا أكل؟", "مش حاسس بالبرد ولا الحر؟"])
def test_no_false_match(api, q):
    client, _, factory = api
    reply = client.post(URL, json=dict(question=q, confirmed=True)).json()
    assert not reply["allow_response_options"] and not reply["options"]
    factory.assert_not_called()
