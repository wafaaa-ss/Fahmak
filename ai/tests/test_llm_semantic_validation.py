"""GPT-02 and F-02 regressions. No models, credentials or external connections."""
import json
import secrets
from unittest.mock import Mock

import httpx
import pytest
from fastapi.testclient import TestClient

from ai.src.classification import intent_router
from ai.src.llm.semantic_validation import TrustedExpectations, comparison_key, validate_response
from ai.src.llm.service import Draft, Generator, VERSION
from backend import main, policy, reviews


def success(*options, kind="single_choice"):
    return dict(status="success", response_type=kind, options=list(options))


@pytest.mark.parametrize("left,right", [
    ("نَعَمْ", "نعم"), ("العــودة", "العودة"), ("لا  أريد", " لا\tأريد "),
    ("أريد", "ا\u0654ريد"),
])
def test_duplicates(left, right):
    result = validate_response("س", success(left, right), policy.SCHEMA)
    assert not result.valid and result.reason == "duplicate_options"


@pytest.mark.parametrize("value", ["", " \t ", "ـَـ"])
def test_empty(value):
    assert validate_response("س", success("نعم", value), policy.SCHEMA).reason == "empty_option"


@pytest.mark.parametrize("change", [
    {"status": "unsupported"}, {"status": "clarification_required"},
    {"response_type": None}, {"response_type": "unknown"}, {"options": []},
    {"options": ["نعم"]}, {"options": ["نعم", None]}, {"extra": 1},
])
def test_inconsistent(change):
    result = validate_response("س", success("نعم", "لا") | change, policy.SCHEMA)
    assert not result.valid and result.reason == "invalid_schema"


def test_meaningful_distinctions_and_no_inference():
    assert comparison_key("لا أريد") != comparison_key("أريد")
    assert comparison_key("علّم") != comparison_key("علم")
    assert comparison_key("أ") != comparison_key("ا")
    question = "أو ولا أو ولا"
    result = validate_response(question, success("أريد", "لا أريد"), policy.SCHEMA)
    assert result.valid and result.reason == "requires_human_review"


@pytest.fixture
def offline(monkeypatch):
    monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", "https://mock.openai.azure.com")
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "offline")
    monkeypatch.setenv("FAHMAK_PROMPT", "V2")
    monkeypatch.setattr(main, "FIXTURES", False)
    monkeypatch.setattr(main, "REVIEW", True)
    monkeypatch.setattr(policy, "remaining", 10)
    monkeypatch.setattr(reviews, "configured", True)
    monkeypatch.setattr(reviews, "queue", {})
    token = secrets.token_hex(32)
    monkeypatch.setattr(reviews, "key", token)
    approved_question, intent = "بتحب مي فاترة ولا باردة؟", "WATER_REQUEST"
    question = "  " + approved_question + "  "
    prediction = dict(intent=intent, margin=0.25, route="classifier_candidate")
    monkeypatch.setattr(intent_router, "classify_question", lambda _: prediction)
    calls = []
    payload = success("  أُريد  ", "لا أريد")

    def reply(request):
        calls.append(json.loads(request.content)["messages"][-1])
        return httpx.Response(200, json={"model": VERSION, "choices": [{
            "finish_reason": "stop", "message": {"role": "assistant", "content": json.dumps(payload)}
        }]})

    factory = Mock(side_effect=lambda: Generator(transport=httpx.MockTransport(reply)))
    monkeypatch.setattr(policy, "Generator", factory)
    return question, prediction, payload, calls, factory, {"Authorization": "Bearer " + token}


def test_trusted_expectations(offline):
    q, _, payload, _, factory, _ = offline
    with factory() as service:
        def generate(expected):
            return service.generate(q, generation_approved=True, expected=expected)

        assert generate(TrustedExpectations(q.strip())).error == "expectation_question_mismatch"
        assert generate(TrustedExpectations(q, "multiple_choice")).error == "response_type_mismatch"
        assert generate(TrustedExpectations(q, required_labels=("غائب",))).error == "missing_alternatives"
        payload["response_type"] = "multiple_choice"
        draft = generate(TrustedExpectations(q, "multiple_choice", ("أريد", "لا أريد")))
        assert draft.options == tuple(payload["options"]) and draft.question == q
        assert not draft.allow_response_options


@pytest.mark.parametrize("status", ["unsupported", "clarification_required"])
def test_safe_empty_responses(offline, status):
    q, _, payload, _, factory, _ = offline
    payload.update(status=status, response_type=None, options=[])
    with factory() as service:
        draft = service.generate(q, generation_approved=True,
                                 expected=TrustedExpectations(q, "single_choice", ("نعم",)))
        assert draft.status == status and not draft.error and not draft.options
    result = policy.respond(policy.Question(question=q, confirmed=True), fixtures=False,
                            review_enabled=True, submit_review=pytest.fail)
    assert result.status == status and not result.allow_response_options


def test_disagreement_stops_before_client(offline):
    q, prediction, _, calls, factory, _ = offline
    prediction["intent"] = "TEMPERATURE_FEELING"
    result = policy.respond(policy.Question(question=q, confirmed=True), fixtures=False,
                            review_enabled=True, submit_review=pytest.fail)
    assert result.status == "clarification_required" and not result.options
    factory.assert_not_called()
    assert not calls


def test_question_binding_and_untrusted_fields(offline, monkeypatch):
    q, _, _, _, _, _ = offline
    generator = Mock()
    generator.return_value.__enter__ = Mock(return_value=generator)
    generator.return_value.__exit__ = Mock(return_value=False)
    generator.generate.return_value = Draft("success", "single_choice", ("نعم", "لا"), question=q.strip())
    monkeypatch.setattr(policy, "Generator", generator)
    with TestClient(main.app) as client:
        body = dict(question=q, confirmed=True)
        path = "/api/v1/responses/generate"
        assert client.post(path, json=body | {"expected": {}}).status_code == 422
        assert client.post(path, json=body).json()["reason"] == "draft_question_mismatch"
    assert not reviews.queue


@pytest.mark.parametrize("action", ["reject", "expire", "approve"])
def test_review_boundary(offline, action):
    q, _, payload, calls, _, auth = offline
    if action != "approve":
        # Structurally valid but unrelated options must never self-authorize.
        payload.update(success("سأفتح الباب", "سأغلق الباب"))
    inbox = "/api/v1/reviews"
    with TestClient(main.app) as owner, TestClient(main.app) as staff:
        result = owner.post("/api/v1/responses/generate", json={"question": q, "confirmed": True}).json()
        assert result["status"] == "review_required" and not result["options"]
        assert not result["allow_response_options"]
        assert calls == [{"role": "user", "content": q}]
        ident = result["review_id"]
        url = inbox + "/" + ident
        view = "/api/v1/responses/" + ident
        assert owner.get(inbox, headers=auth).status_code == 403
        assert staff.get(inbox).status_code == 403
        assert staff.get(inbox, headers=auth).json() == [{"review_id": ident, "question": q,
            "options": payload["options"], "response_type": payload["response_type"]}]
        assert not owner.get(view).json()["options"]
        assert staff.post(url, headers=auth, json={"decision": "approve"}).status_code == 422
        if action == "expire":
            reviews.queue[ident].expires = 0
            assert owner.get(view).status_code == 404
        else:
            body = dict(decision=action, roles_and_meaning_correct=True,
                        alternatives_complete=True, safe_and_patient_controlled=True)
            assert staff.post(url, headers=auth, json=body).status_code == 200
            assert staff.get(view).status_code == 404
            final = owner.get(view).json()
            assert final["allow_response_options"] is (action == "approve")
            assert final["options"] == (payload["options"] if action == "approve" else [])
            if action == "reject":
                assert final["status"] == "clarification_required"
        assert staff.post(url, headers=auth, json={"decision": "reject"}).status_code == 409



@pytest.mark.parametrize("q,intent", [
    ("محتاجة مساعدة هسا؟", "GENERAL_NEEDS"),
    ("بدك أساعدك؟", "GENERAL_NEEDS"),
    ("مرتاح بالسرير؟", "COMFORT_CHECK"),
    ("بتحب تفطر؟", "FOOD_REQUEST"),
    ("بدك نغير وضعيتك؟", "POSITION_CHANGE"),
    ("حابة تروحي عالحمام؟", "TOILET_REQUEST"),
    ("عندك دوخة؟", "DIZZINESS_PRESENCE"),
])
def test_scoped_generation_budget(offline, monkeypatch, q, intent):
    _, prediction, payload, calls, _, _ = offline
    monkeypatch.setattr(policy, "remaining", 1)
    payload.update(success("نعم", "لا"))
    url = "/api/v1/responses/generate"
    with TestClient(main.app) as client:
        def ask(text):
            return client.post(url, json=dict(question=text, confirmed=True)).json()

        assert ask(q)["reason"] == "verifier_disagreement"
        prediction.update(intent=intent)
        for unsafe in ("مش " + q, q + " بدك تنام؟", "شو الدوا المناسب؟", "بدك إياها؟"):
            assert not ask(unsafe)["allow_response_options"]
        assert not calls and policy.remaining == 1
        draft = ask(q)
        assert draft["reason"] == "pending_human_review" and not draft["options"]
        assert ask(q)["reason"] == "budget_exhausted"
        assert calls == [{"role": "user", "content": q}]
