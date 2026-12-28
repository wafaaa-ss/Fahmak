"""Generate unapproved drafts for an already eligible question. No routing or release."""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
from typing import Literal

import httpx
from jsonschema import Draft202012Validator

from .semantic_validation import TrustedExpectations, validate_response

ROOT = Path(__file__).parent
VERSION = "gpt-4.1-mini-2025-04-14"
HASHES = {
    "V2": "dd5ee387d778f388868691bd6d2f43b0142aedec8c67208cded4c52e4fe6fdc0",
    "V3": "3c0a25342431aedf3edc6d36263bc1c5c1fb7ff1c5625772d2d36a4c14983d80",
    "schema": "343007565358adf3994ff7e1348e8d58a25fae8ea9c3e26299af4f9c6fe34930",
}


def _frozen(path, key):
    data = path.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(data).hexdigest() != HASHES[key]:
        raise ValueError("Unapproved resource")
    return data


def _unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("Duplicate key")
    return dict(pairs)


def _reject(value):
    raise ValueError("Nonstandard JSON constant")


def _parse(text):
    return json.loads(text, object_pairs_hook=_unique, parse_constant=_reject)


@dataclass(frozen=True)
class Draft:
    status: Literal["success", "clarification_required", "unsupported", "technical_error"]
    response_type: str | None = None
    options: tuple[str, ...] = ()
    error: str | None = None
    question: str | None = None

    @property
    def allow_response_options(self) -> bool:
        return False


def _failure(code):
    return Draft("technical_error", error=code)


class Generator:
    """Server-side Azure OpenAI v1 client. Use one context per service lifetime."""

    def __init__(self, *, transport=None):
        endpoint = os.getenv("AZURE_OPENAI_ENDPOINT", "").rstrip("/")
        key = os.getenv("AZURE_OPENAI_API_KEY", "").strip()
        variant = os.getenv("FAHMAK_PROMPT", "V2")
        if not re.fullmatch(r"https://[a-z0-9-]+\.openai\.azure\.com", endpoint):
            raise ValueError("Expected an Azure OpenAI HTTPS resource origin")
        if not key or not key.isascii() or not key.isprintable() or variant not in ("V2", "V3"):
            raise ValueError("Missing key or invalid FAHMAK_PROMPT")
        self._prefix = _frozen(ROOT / "prompts" / f"dynamic_response_prompt_{variant.lower()}.txt", variant)
        schema = json.loads(_frozen(ROOT / "schemas" / "response_schema.json", "schema"))
        Draft202012Validator.check_schema(schema)
        self._validator = Draft202012Validator(schema)
        self._client = httpx.Client(
            base_url=endpoint + "/openai/v1/",
            headers={"Authorization": "Bearer " + key},
            transport=transport if transport is not None else httpx.HTTPTransport(retries=0),
            timeout=httpx.Timeout(15, connect=5), follow_redirects=False, trust_env=False,
        )

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self._client.close()

    def generate(self, question: str, *, generation_approved: bool = False,
                 expected: TrustedExpectations | None = None) -> Draft:
        if generation_approved is not True:
            return _failure("generation_blocked")
        if not isinstance(question, str) or not question.strip():
            return _failure("invalid_input")
        messages = json.loads(self._prefix)
        messages.append({"role": "user", "content": question})
        try:
            response = self._client.post("chat/completions", json={
                "model": "gpt-4.1-mini", "messages": messages, "temperature": 0,
                "top_p": 1, "max_completion_tokens": 256, "frequency_penalty": 0,
                "presence_penalty": 0, "n": 1,
            })
        except httpx.TimeoutException:
            return _failure("timeout")
        except (httpx.HTTPError, UnicodeError):
            return _failure("transport")
        if response.status_code == 429:
            return _failure("rate_limited")
        if response.status_code != 200:
            return _failure("provider_error")
        try:
            body = _parse(response.text)
            if body["model"] != VERSION:
                return _failure("version_changed")
            choice, = body["choices"]
            message = choice["message"]
            if (choice["finish_reason"] != "stop" or message["role"] != "assistant"
                    or message.get("refusal") or message.get("tool_calls")):
                return _failure("incomplete")
            obj = _parse(message["content"])
            check = validate_response(question, obj, self._validator, expected=expected)
            if not check.valid:
                return _failure(check.reason)
            return Draft(obj["status"], obj["response_type"], tuple(obj["options"]), question=question)
        except (KeyError, TypeError, ValueError, RecursionError):
            return _failure("invalid_response")
