"""One dedicated, authenticated, offline llama.cpp process per worker."""
from contextlib import contextmanager
from http.client import HTTPConnection
import json
import secrets
import socket
import subprocess
import time

SCHEMA = {
    "type": "object",
    "properties": {
        "decision": {"type": "string", "enum": ["KEEP", "CORRECT", "CLARIFY"]},
        "corrected_text": {"type": "string"},
    },
    "required": ["decision", "corrected_text"],
    "additionalProperties": False,
}


@contextmanager
def local_model(server, gguf, timeout=30, *, device=None):
    host = "127.0.0.1"
    with socket.socket() as sock:
        sock.bind((host, 0))
        port = sock.getsockname()[1]
    key = secrets.token_hex(32)
    process = subprocess.Popen([
        str(server), "-m", str(gguf), "--host", host, "--port", str(port),
        "--offline", "--no-webui", "--log-disable", "--reasoning", "off",
        "--api-key", key, "-c", "2048", "-np", "1", "-t", "4", "-ngl", "all" if device else "0",
        *(["--device", device] if device else []),
    ], stdout=subprocess.DEVNULL)

    def request(path, data=None):
        if process.poll() is not None:
            raise ConnectionError("Local model exited")
        conn = HTTPConnection(host, port, timeout=timeout if data else 1)
        try:
            conn.request("POST" if data else "GET", path, json.dumps(data) if data else None,
                         {"Authorization": "Bearer " + key, "Content-Type": "application/json"})
            response = conn.getresponse()
            if response.status != 200:
                raise ConnectionError("Local model unavailable")
            return json.loads(response.read(65536))
        finally:
            conn.close()

    def infer(system, payload):
        result = request("/v1/chat/completions", {
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": payload}],
            "temperature": 0, "max_tokens": 256,
            "response_format": {"type": "json_object", "schema": SCHEMA},
        })
        choice = result["choices"][0]
        if choice["finish_reason"] != "stop":
            raise ValueError("Incomplete generation")
        return choice["message"]["content"]

    try:
        deadline = time.monotonic() + 60
        while True:
            try:
                if request("/health").get("status") == "ok":
                    break
            except OSError:
                if process.poll() is not None:
                    raise
            if time.monotonic() >= deadline:
                raise TimeoutError("Local model startup")
            time.sleep(.2)
        yield infer
    finally:
        if process.poll() is None:
            process.terminate()
        process.wait()
