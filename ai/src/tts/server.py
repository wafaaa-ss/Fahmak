"""Serve local WAV audio beside Fahmak's frontend without a shared backend."""

import argparse
import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from concurrent.futures import Future
from threading import Lock
from time import perf_counter

from .engine import Nabra, VOICE
from .text import MAX_SPEECH_LENGTH, MAX_TEXT_LENGTH, validate_text

LOOPBACK_ORIGIN = re.compile(r"https?://(?:localhost|127\.0\.0\.1|\[::1\])(?::\d{1,5})?")
MAX_REQUEST_BYTES = 8192
MAX_PREPARE_BYTES = 49152


class SpeechHandler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(15)
        super().setup()

    def log_message(self, *_):
        # Do not log request paths, headers, or patient text.
        pass

    def _authorized(self):
        port = self.server.server_port
        if self.headers.get("Host") not in {f"localhost:{port}", f"127.0.0.1:{port}"}:
            self._json(403, {"error": "loopback_host_required"})
            return False
        origin = self.headers.get("Origin")
        if origin is not None and not LOOPBACK_ORIGIN.fullmatch(origin):
            self._json(403, {"error": "loopback_origin_required"})
            return False
        return True

    def _respond(self, status, mime, content, *, duration=None):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Vary", "Origin")
        origin = self.headers.get("Origin")
        if origin and LOOPBACK_ORIGIN.fullmatch(origin):
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
        if duration is not None:
            self.send_header("Server-Timing", f"nabra;dur={duration:.1f}")
        self.end_headers()
        self.wfile.write(content)

    def _json(self, status, value):
        self._respond(status, "application/json", json.dumps(value).encode("utf-8"))

    def do_OPTIONS(self):
        if self._authorized():
            self._respond(204, "text/plain", b"")

    def do_GET(self):
        if not self._authorized():
            return
        if self.path == "/health":
            self._json(200, {"status": "ready", "voice": VOICE, "device": "cpu"})
        else:
            self._json(404, {"error": "not_found"})

    def do_POST(self):
        if not self._authorized():
            return
        if self.path not in {"/synthesize", "/prepare"}:
            self._json(404, {"error": "not_found"})
            return
        if self.headers.get_content_type() != "application/json":
            self._json(415, {"error": "expected_json"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            limit = MAX_PREPARE_BYTES if self.path == "/prepare" else MAX_REQUEST_BYTES
            if not 0 < length <= limit:
                self._json(413, {"error": "request_size_limit"})
                return
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            if self.path == "/prepare":
                self._prepare(body)
                return
            prepared = isinstance(body, dict) and body.get("prepared") is True
            text = validate_text(
                body.get("text") if isinstance(body, dict) else None,
                MAX_SPEECH_LENGTH if prepared else MAX_TEXT_LENGTH,
            )
        except TimeoutError:
            self._json(408, {"error": "request_timeout"})
            return
        except ValueError:
            self._json(400, {"error": "invalid_arabic_text"})
            return

        try:
            start = perf_counter()
            wav = self.server.render_once(text, prepared)
            if wav is None:
                self._json(503, {"error": "tts_busy"})
                return
            duration = (perf_counter() - start) * 1000
        except ValueError:
            self._json(400, {"error": "unspeakable_text"})
        except Exception:
            self._json(500, {"error": "tts_failed"})
        else:
            try:
                self._respond(200, "audio/wav", wav, duration=duration)
            except (ConnectionError, TimeoutError):
                pass  # The frontend may have cancelled its audio request.

    def _prepare(self, body):
        texts = body.get("texts") if isinstance(body, dict) else None
        if not isinstance(texts, list) or not 0 < len(texts) <= 32:
            self._json(400, {"error": "invalid_text_batch"})
            return
        results = []
        for text in texts:
            try:
                validate_text(text)
                results.append(self.server.engine.prepare(text))
            except ValueError:
                results.append(None)
        try:
            self._json(200, {"texts": results})
        except (ConnectionError, TimeoutError):
            pass


class SpeechServer(ThreadingHTTPServer):
    def __init__(self, engine, port):
        self.engine = engine
        self.pending = {}
        self.pending_lock = Lock()
        super().__init__(("127.0.0.1", port), SpeechHandler)

    def render_once(self, text, prepared):
        # Only concurrent requests share work. Never retain completed patient audio.
        key = (text, prepared)
        with self.pending_lock:
            job = self.pending.get(key)
            owner = job is None
            if owner:
                if len(self.pending) >= 3:
                    return None
                job = self.pending[key] = Future()
        if not owner:
            return job.result()
        try:
            wav = self.engine.wav(text, prepared=True) if prepared else self.engine.wav(text)
            job.set_result(wav)
            return wav
        except Exception as exc:
            job.set_exception(exc)
            raise
        finally:
            with self.pending_lock:
                del self.pending[key]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--threads", type=int, choices=range(1, 17), default=4)
    args = parser.parse_args()
    start = perf_counter()
    engine = Nabra(threads=args.threads)
    with SpeechServer(engine, args.port) as server:
        print(
            f"Nabra {VOICE} ready on http://127.0.0.1:{server.server_port} "
            f"after {perf_counter() - start:.2f}s", flush=True
        )
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
