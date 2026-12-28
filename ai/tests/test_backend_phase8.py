"""Offline checks only. No real classifier, speech or provider."""
import hashlib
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
    classify.return_value.update(intent="OTHER")
    assert client.post(URL, json=body).json()["status"] == "unsupported"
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


def test_reconfirm_bound_revision(api):
    client, classify, factory = api
    ident = "a" * 32
    client.cookies.set("fahmak_review", "local")
    main.pending[ident] = (time.monotonic()+300, hashlib.sha256(b"local").digest(),
                           dict(raw_text="بدك مي", decision="KEEP"))
    body = dict(draft_id=ident, question="بدك مي", confirmed=True)
    result = client.post(URL, json=body).json()
    assert result["original_question"] == "بدك مي"
    assert client.post(URL, json=body).status_code == 409
    retry = client.post(URL, json=body | {"draft_id": result["draft_id"]})
    assert retry.json()["reason"] == "revise_question"
    body.update(question="بدك تشرب مي؟", draft_id=result["draft_id"])
    with TestClient(main.app) as other:
        assert other.post(URL, json=body).status_code == 409
    assert not client.post(URL, json=body | {"confirmed": False}).json()["allow_response_options"]
    assert client.post(URL, json=body).json()["allow_response_options"]
    assert client.post(URL, json=body).status_code == 409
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
