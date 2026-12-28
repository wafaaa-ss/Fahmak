"""Local-only shadow demo. Paths are relative to the working directory."""
import argparse
import json
from time import perf_counter

from .local_model import local_model
from .speech_service import DEFAULT_ADAPTER, SpeechService, review_transcript


def arguments():
    parser = argparse.ArgumentParser()
    parser.add_argument("--adapter", default=DEFAULT_ADAPTER)
    parser.add_argument("--server", default=".local/bin/llama-server.exe")
    parser.add_argument("--gguf", default=".local/q.gguf")
    parser.add_argument("--device", help="llama.cpp device from --list-devices")
    parser.add_argument("--offline", action="store_true", help="Always offline")
    return parser


def main():
    parser = arguments()
    parser.add_argument("audio", nargs="+")
    parser.add_argument("--experimental", action="store_true")
    args = parser.parse_args()
    start = perf_counter()
    service = SpeechService(args.adapter, local_files_only=True)
    service.load()
    with local_model(args.server, args.gguf, device=args.device) as infer:
        startup = perf_counter() - start
        for audio in args.audio:
            begin = perf_counter()
            raw, evidence = service.transcribe_with_evidence(audio)
            decoded = perf_counter()
            draft = review_transcript(raw, "fahmak-v1", infer, evidence,
                                      shadow=not args.experimental)
            end = perf_counter()
            draft.update(startup_s=startup, asr_s=decoded-begin, review_s=end-decoded,
                         latency_s=end-begin, adapter_tensors=service.adapter_tensor_count)
            print(json.dumps(draft, ensure_ascii=False, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
