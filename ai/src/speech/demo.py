import argparse
import json
from .speech_service import SpeechService

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("audio")
    ap.add_argument("--offline", action="store_true")
    args = ap.parse_args()
    print(json.dumps(SpeechService(local_files_only=args.offline).process_audio(args.audio),
                     ensure_ascii=False, indent=2))
