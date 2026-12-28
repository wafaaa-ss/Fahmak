"""Offline only. Numeric markers are plumbing fixtures, never evaluation questions."""
import csv
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace as Obj
import shutil

import nbformat
import pytest

ROOT = Path(__file__).parents[1] / "src/llm"


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


@pytest.fixture
def setup(tmp_path):
    book = nbformat.read(next(ROOT.glob("notebooks/08_*.ipynb")), 4)
    nbformat.validate(book)
    original = nbformat.read(next(ROOT.glob("notebooks/07*optimization.ipynb")), 4)
    assert book.cells[4].source == original.cells[4].source
    assert "max_retries=0" in book.cells[12].source
    for folder in ("prompts", "schemas", "evaluation"):
        for path in (ROOT / folder).glob("*"):
            if path.is_file():
                shutil.copy(path, tmp_path)
    data = tmp_path / "final_cases.csv"
    template = (tmp_path / "final_cases_template.csv").read_text(encoding="utf8")
    assert len(template.splitlines()) == 1
    data.write_text(template.rstrip() + "\n" + "".join(
        f"F{i:02},marker,س{i},success,single_choice,hidden{i}\n" for i in range(1, 41)
    ), encoding="utf8")
    scope = {}

    def execute(i):
        source = book.cells[i].source.replace("'/content'", repr(str(tmp_path)))
        exec(compile(source, f"cell{i}", "exec"), scope)

    execute(1)
    assert scope["RUN"] is False and scope["PREFLIGHT"] is False
    with pytest.raises(ValueError, match="fingerprint"):
        execute(3)
    scope["APPROVED_SHA256"] = hashlib.sha256(data.read_bytes()).hexdigest()
    for i, cell in enumerate(book.cells):
        if i > 1 and cell.cell_type == "code":
            execute(i)
    return scope, execute


def test_preflight(setup):
    s, execute = setup
    for name, args in [("hosted", ()), ("run", (None,)), ("dispatch", (None, None)),
                       ("history", ()), ("write", (s["OUT"], {})), ("export", ([], []))]:
        with pytest.raises(RuntimeError, match="disabled"):
            s[name](*args)
    assert not s["OUT"].exists()
    data = s["DATA"]
    original = data.read_text(encoding="utf8")
    for bad in [original.splitlines()[0], original.replace("س2,", "س1,"),
                original.replace("س1,", s["baseline"]["warmup_question"] + ","),
                original.replace("hidden1\n", "\n")]:
        data.write_text(bad, encoding="utf8")
        with pytest.raises(ValueError):
            execute(3)
        assert s["PREFLIGHT"] is False


class Clock:
    now = 0

    def perf_counter(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class Limit(Exception):
    status_code = 429


def test_recovery_and_blinding(setup):
    s, _ = setup
    s.update(RUN=True, time=Clock())
    sent = []

    def create(messages, **settings):
        assert settings == s["settings"]
        item = s["plan"][len(sent)]
        assert messages == s["prompts"][item["prompt_version"]] + [
            {"role": "user", "content": item["question"]}]
        if len(sent) == 5 and not s["RESUME_429"]:
            raise Limit()
        sent.append(messages)
        s["time"].now += 1
        text = "{" if len(sent) == 4 else s["prefix"][2]["content"]
        return Obj(id=str(len(sent)), model=s["version"], usage=Obj(prompt_tokens=2,
                   completion_tokens=1), choices=[Obj(message=Obj(content=text), finish_reason="stop")])

    client = Obj(chat=Obj(completions=Obj(create=create)))
    for confirm in ["", "wrong"]:
        s["RESUME_429"] = confirm
        with pytest.raises(RuntimeError, match="429"):
            s["run"](client)
        assert len(sent) == 5
    s["RESUME_429"] = s["history"]()[2]
    s["run"](client)
    folder = s["OUT"] / "exports"
    rows = read(folder / "results.csv")
    assert len(sent) == 82 and len(rows) == 80
    assert len({(r["case_id"], r["prompt_version"]) for r in rows}) == 80
    assert all(float(r["api_seconds"]) == 1 and float(r["wait_seconds"]) == 14 for r in rows)
    assert rows[1]["structure"].startswith("Parse") and rows[1]["raw_output"] == "{"
    assert len(json.loads((folder / "run_log.json").read_bytes())["events"]) == 83
    key = read(folder / "private_key.csv")
    assert len({x["blind_id"] for x in key}) == 160
    for reviewer in "AB":
        sheet = read(folder / f"reviewer_{reviewer}.csv")
        assert len(sheet) == 80
        assert {r["blind_id"] for r in sheet} == {k["blind_id"] for k in key if k["reviewer"] == reviewer}
        assert all(set(r) == {"blind_id","question","expected_status","expected_response_type",
            "expected_behavior","raw_output","Overall evaluation","Notes","Reviewer",*s["criteria"]}
            and all(not r[k] for k in s["criteria"]) for r in sheet)
    before = {f: f.read_bytes() for f in folder.iterdir()}
    s["hosted"]()
    assert all(f.read_bytes() == content for f, content in before.items())
    (s["OUT"] / "00083.outcome.json").unlink()
    with pytest.raises(RuntimeError, match="Uncertain"):
        s["run"](client)


def test_timeout_blocks_resume(setup):
    s, _ = setup
    s.update(RUN=True, time=Clock())

    def timeout(**kwargs):
        raise TimeoutError()

    client = Obj(chat=Obj(completions=Obj(create=timeout)))
    with pytest.raises(RuntimeError, match="Stopped"):
        s["run"](client)
    with pytest.raises(RuntimeError, match="Blocked"):
        s["run"](client)


def test_version_change_and_input_drift(setup):
    s, _ = setup
    s.update(RUN=True, time=Clock())
    response = Obj(id="fake", model="changed", usage=Obj(prompt_tokens=1, completion_tokens=1),
                   choices=[Obj(message=Obj(content="{}"), finish_reason="stop")])
    client = Obj(chat=Obj(completions=Obj(create=lambda **kwargs: response)))
    with pytest.raises(RuntimeError, match="Unexpected model"):
        s["run"](client)
    with pytest.raises(RuntimeError, match="Blocked"):
        s["run"](client)
    s["DATA"].write_bytes(b"changed")
    with pytest.raises(ValueError, match="Inputs changed"):
        s["run"](client)


def test_service_matches_frozen_run(setup, monkeypatch):
    import httpx
    from src.llm.service import Generator, VERSION

    s, _ = setup
    recorded = json.loads(next(ROOT.glob("results/*/phase_2e/*run_log.json")).read_bytes())["metadata"]
    assert VERSION == s["version"] == recorded["model_version"]
    assert s["settings"] == recorded["settings"]
    monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", "https://mock.openai.azure.com")
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "offline")
    requests = []

    def capture(req):
        requests.append(json.loads(req.content))
        return httpx.Response(503)

    for item in s["plan"][:2]:
        monkeypatch.setenv("FAHMAK_PROMPT", item["prompt_version"])
        with Generator(transport=httpx.MockTransport(capture)) as service:
            service.generate(item["question"], generation_approved=True)
        assert requests[-1] == dict(s["settings"], messages=s["messages"](item))
