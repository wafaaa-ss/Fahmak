# Fahmak V1 Arabic speech worker

Use 64-bit Python 3.12 in a separate worker. The shared AI environment pins
Transformers 4 and this adapter uses Transformers 5. Do not combine the lists.
The worker needs the private adapter at `ai/models/fahmak_v1/adapter/`.
Leave an installed adapter intact. On a new machine only, run
`python -m ai.src.speech.install_adapter <trusted-archive.zip>` from the root.

## PowerShell from the repository root

```powershell
py -3.12 -m venv ai/.venv-speech
$p = 'ai/.venv-speech/Scripts/python.exe'
& $p -m pip install -r ai/requirements-whisper.txt
& $p -m pip check
& $p -c "from ai.src.speech.speech_service import SpeechService; s=SpeechService(); s.load(); print(s.device, s.adapter_tensor_count)"
& $p -m ai.src.speech.demo --offline 'C:\authorized\question.ogg'
```

With uv, use `uv venv --python 3.12 ai/.venv-speech` and
`uv pip install --python $p -r ai/requirements-whisper.txt` instead.
The first load downloads oddadmix/whisper-large-v3-turbo-arabic-dialectal-v2
to the local Hugging Face cache. Do this before handling any recordings.
Loading checks the local processor, Arabic token, rank-8 q/v projection adapter
and active tensors against the saved safetensors. FFmpeg on PATH takes priority
over the imageio-ffmpeg binary. The demo prints transcripts, so use only
de-identified test audio in a private terminal.

## Backend contract

```python
from ai.src.speech.speech_service import SpeechService
from ai.src.speech.semantic_validation import confirm_question

speech = SpeechService(local_files_only=True)
speech.load()  # once at worker startup
draft = speech.process_audio(server_owned_recording_path)
```

Run blocking inference outside the async request loop. Reuse one service per
worker. Accept one question up to 30 seconds. Limit upload size, allow only
self-contained audio, and supply a server-controlled local file path. Never
pass arbitrary client paths or URLs. Remove temporary audio after processing.
Handle invalid audio (ValueError) with a re-record prompt, decode timeouts
with retry, and startup failures as service unavailable. Never log recordings,
transcripts, callback payloads or internal error details.

Return the draft for review. Show raw_text unchanged alongside suggestions.
The text field is a preview only. decision can be NO_KNOWN_CORRECTION,
CORRECTION_SUGGESTED or CLARIFY, plus KEEP or CORRECT with a callback.
For CLARIFY ask for a new recording or an explicit corrected question.
All drafts have requires_confirmation=true, confirmed=false and
can_generate_options=false.

Bind the draft to the questioner and revision on the server. Only after that
person reviews the exact final wording and explicitly confirms it, call
`confirm_question(reviewed_text, confirmed_by_questioner, draft=draft)`. Reject stale
reviews and reset confirmation on edits. Pass only this successful result to
answer generation. Never trust client-supplied eligibility flags. Authentication
and binding the review event to the draft belong to the backend.

No LLM is configured. An approved callback can later accept
`(system_prompt, user_json)` and return a dict or JSON string with decision,
corrected_text and reason. Pass it via `process_audio(path, call_llm=callback)`
only with permission to share that text. A CORRECT response must match a local
candidate. Invalid responses and exceptions yield CLARIFY. Ambiguous inputs
bypass the callback. To change ASR, call `review_transcript(raw, model_name)`
with the replacement transcript.

## Checks

```powershell
Push-Location ai
.venv-speech/Scripts/python.exe -m unittest discover -s tests -p '*whisper*.py' -v
Pop-Location
```

Set `$env:FAHMAK_VERIFY_MODEL = '1'` before running the suite for an offline
adapter check. Set `$env:FAHMAK_TEST_AUDIO` to an absolute authorized recording
path as well to run inference without printing its transcript.
Logic tests use simulated callbacks. A successful model load and one recording
are smoke checks only. They do not establish accuracy or clinical suitability.
