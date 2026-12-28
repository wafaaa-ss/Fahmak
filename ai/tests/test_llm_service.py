import json
import httpx
import pytest

from src.llm.service import Generator, VERSION

GOOD = '{"status":"success","response_type":"single_choice","options":["نعم","لا"]}'


@pytest.fixture
def fake(monkeypatch):
    monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", "https://mock.openai.azure.com/")
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "offline")
    monkeypatch.setenv("FAHMAK_PROMPT", "V2")
    calls = []
    state = dict(status=200, model=VERSION, text=GOOD, finish="stop")

    def handler(req):
        assert str(req.url) == "https://mock.openai.azure.com/openai/v1/chat/completions"
        assert req.headers["Authorization"] == "Bearer offline"
        calls.append(json.loads(req.content))
        if state["status"] == 0:
            raise httpx.ReadTimeout("offline")
        return httpx.Response(state["status"], json={
            "model": state["model"], "choices": [{
                "finish_reason": state["finish"],
                "message": {"content": state["text"], "role": "assistant"},
            }],
        })

    return httpx.MockTransport(handler), calls, state


@pytest.mark.parametrize("version,size", [("V2", 14), ("V3", 26)])
def test_fresh_and_unapproved(fake, monkeypatch, version, size):
    transport, calls, _ = fake
    monkeypatch.setenv("FAHMAK_PROMPT", version)
    with Generator(transport=transport) as service:
        assert service.generate("blocked").error == "generation_blocked"
        assert service.generate(" ", generation_approved=True).error == "invalid_input"
        assert not calls
        for q in ["first", "second"]:
            draft = service.generate(q, generation_approved=True)
            assert draft.status == "success" and not draft.allow_response_options
            payload = calls[-1]
            assert len(payload["messages"]) == size
            assert payload["messages"][-1] == {"role": "user", "content": q}
            assert payload["temperature"] == 0 and payload["max_completion_tokens"] == 256
        assert len(calls) == 2


@pytest.mark.parametrize("change", [
    {"status": 429}, {"status": 0}, {"status": 503}, {"status": 302},
    {"finish": "length"}, {"model": "unexpected"}, {"text": None},
    {"text": GOOD + "!"}, {"text": GOOD.replace('{"status"', '{"status":"success","status"')},
    {"text": GOOD.replace('"لا"', 'NaN')}, {"text": GOOD.replace('لا', ' نعم ')},
    {"text": GOOD.replace('success', 'unsupported')},
])
def test_fail_closed_once(fake, change):
    transport, calls, state = fake
    state.update(change)
    with Generator(transport=transport) as service:
        draft = service.generate("input", generation_approved=True)
        assert len(calls) == 1 and draft.status == "technical_error"
        assert draft.error and not draft.options and not draft.allow_response_options
        if change.get("status") in (0, 429):
            assert draft.error == {0: "timeout", 429: "rate_limited"}[change["status"]]


@pytest.mark.parametrize("status", ["clarification_required", "unsupported"])
def test_empty_status(fake, status):
    transport, _, state = fake
    state["text"] = json.dumps(dict(status=status, response_type=None, options=[]))
    with Generator(transport=transport) as service:
        draft = service.generate("input", generation_approved=True)
        assert draft.status == status and not draft.error and not draft.options


@pytest.mark.parametrize("name,value", [("AZURE_OPENAI_API_KEY", ""),
    ("FAHMAK_PROMPT", "unknown"), ("AZURE_OPENAI_ENDPOINT", "https://example.com")])
def test_config(fake, monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    with pytest.raises(ValueError):
        Generator(transport=fake[0])
