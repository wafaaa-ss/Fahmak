# Fahmak Speech AI | Palestinian Arabic question review

Fahmak (فاهمك) is an AI-powered augmentative and alternative communication
(AAC) application for healthcare conversations. A staff member can ask a
question in Palestinian Arabic. Speech AI transcribes it and flags possible
recognition errors so the questioner can check what the patient will be asked.

**Research MVP.** The module returns a review draft. Only the questioner can
approve the final wording. Generating patient answer options is a separate,
planned step. Fahmak has not been clinically validated as a medical device.

[Setup](#installation) · [Backend contract](#backend-integration) ·
[Tests](#testing) · [Pilot results](#dataset-and-training)

## Architecture

```mermaid
flowchart TD
    A["Audio input • one local question"] --> F["FFmpeg • mono 16 kHz"]
    F --> W["Whisper ASR • Arabic transcription"]
    L["Fahmak V1 LoRA adapter"] --> W
    W --> M["Medical Context Correction • preserve raw text"]
    M -->|Default or unclear input| D["Review draft • generation blocked"]
    M -->|Eligible input and callback supplied| S["Semantic Validation interface"]
    S -.-> P["Planned • team-selected LLM"]
    S --> D
    D --> R["Planned UI • questioner reviews or edits"]
    R -->|Re-record| A
    R --> C{"Explicit question confirmation"}
    C -->|Missing or invalid| R
    C -->|Accepted by confirm_question| Q["Confirmed question"]
    Q -.-> G["Planned • LLM answer generation for patient"]
```

The Python worker implements decoding, transcription, rule-based review, the
optional callback contract and the confirmation guard. The backend must bind
the review to the right user and draft. The diagram's UI and LLM nodes are
integration points outside this module.

## Model

Fahmak V1 combines [the Arabic dialectal Whisper base](https://huggingface.co/oddadmix/whisper-large-v3-turbo-arabic-dialectal-v2)
(`oddadmix/whisper-large-v3-turbo-arabic-dialectal-v2`) with a private
low-rank adaptation (LoRA) checkpoint. The base supplies the speech model.
Training kept its weights frozen and learned small updates to attention
projections. This limits trainable parameters on a small dataset and lets
the team distribute the adaptation separately. **Both artifacts are required.**

The installed adapter matched the pilot archive byte for byte for
`adapter_model.safetensors`. Its tokenizer matched the base tokenizer.
Local verification found 51,866 tokens, Arabic token ID 50272, 128 mel bins
and 160 active LoRA tensors matching the saved weights.

## Dataset and training

The team recorded **124 Palestinian Arabic medical questions** from four
speakers, about **5.56 minutes** in total. Three speakers contributed 94
training recordings. The fourth supplied all 30 pilot validation recordings.

| Pilot setting | Recorded value |
|---|---|
| LoRA | Rank 8, alpha 16, dropout 0.05, no bias, `q_proj` and `v_proj` |
| Optimization | AdamW, learning rate 0.00005, weight decay 0.01, gradient norm limit 1.0 |
| Schedule | 3 epochs, batch size 1, gradient accumulation every 4 steps, seed 42 |
| Compute | CUDA FP16 autocast, gradient checkpointing |
| Pilot decoding | Arabic transcription, no sampling, one beam, up to 100 new tokens |
| Training environment | PyTorch 2.14.1+cu130, Transformers 5.24.1, PEFT 0.22.0, JiWER 4.0.0 |

| Epoch | Training loss | Validation loss |
|---:|---:|---:|
| 1 | 0.3602 | 0.2350 |
| 2 | 0.3069 | 0.2103 |
| 3 | 0.2350 | 0.1881 |

The training loop restored the lowest validation-loss checkpoint (epoch 3).
The notebook normalized Unicode to NFC, removed Arabic diacritics and
tatweel, replaced punctuation with spaces and collapsed whitespace. JiWER
compared cleaned references and predictions across the validation corpus.

| Same 30 validation recordings | Word error rate (WER) | Character error rate (CER) |
|---|---:|---:|
| Base model | 23.65% | 5.95% |
| Fahmak V1 | 20.27% | 5.22% |

Lower is better. WER fell by 3.38 percentage points. The validation speaker
was held out of training, but these recordings guided checkpoint selection.
They cannot establish performance on independent speakers or medical safety.
The worker currently caps generation at **96** new tokens, so its settings
also differ slightly from the pilot.

**Evidence.** The private `fahmak_lora_pilot.zip` contains `pilot_config.json`,
`manifest.csv`, `training_history.csv` and `validation_comparison.csv`.
`whisper_finetuning.ipynb` describes optimization, normalization and checkpoint
selection. Duration is the team's estimate. Keep these source records private.

## Module layout

Paths below are relative to `ai/`.

| Path | Responsibility |
|---|---|
| [requirements-whisper.txt](../requirements-whisper.txt) | Isolated speech dependencies |
| [src/speech/speech_service.py](../src/speech/speech_service.py) | FFmpeg, model checks, inference and draft assembly |
| [src/speech/medical_correction.py](../src/speech/medical_correction.py) | Six local correction rules and decision logic |
| [src/speech/semantic_validation.py](../src/speech/semantic_validation.py) | Callback contract and confirmation |
| [src/speech/install_adapter.py](../src/speech/install_adapter.py) | Trusted ZIP installer |
| [src/speech/demo.py](../src/speech/demo.py) | Command-line transcription and JSON preview |
| `models/fahmak_v1/adapter/` | Ignored local weights, configuration, processor and tokenizer |
| [tests/test_whisper_speech_logic.py](../tests/test_whisper_speech_logic.py) | Logic, decoding and opt-in model tests |

## Installation

Run PowerShell from the **repository root**. Use a dedicated 64-bit Python
3.12 environment. The shared AI requirements pin Transformers below 5.
Keep this worker separate from that environment.

### 1. Prepare the worker

For a fresh checkout with uv on PATH, run the following. If the environment
already exists, set `$p` and skip creation. The last two commands work in
the existing environment without uv.

```powershell
$p = 'ai/.venv-speech/Scripts/python.exe'
uv venv --python 3.12 ai/.venv-speech
uv pip install --python $p -r ai/requirements-whisper.txt
uv pip check --python $p
& $p -c "import torch; print(torch.__version__, torch.cuda.is_available())"
& $p -c "import shutil, subprocess, imageio_ffmpeg as f; subprocess.run([shutil.which('ffmpeg') or f.get_ffmpeg_exe(), '-version'], check=True)"
```

The requirements pin Transformers 5.24.1, PEFT 0.22.0 and Accelerate 1.16.0,
and include PyTorch, NumPy, safetensors and imageio-ffmpeg. A system FFmpeg
on PATH takes precedence over the bundled fallback. The worker selects CUDA
FP16 if PyTorch reports CUDA available, otherwise CPU FP32. GPU deployments
need a CUDA-capable PyTorch build and compatible driver. Local testing used
Python 3.12.16, PyTorch 2.16.0+cpu and FFmpeg 9.0.2.

### 2. Install the private adapter once

Skip this step if the adapter is installed. On a new machine, obtain the
trusted pilot ZIP privately. Run the following with its actual path.

```powershell
$archive = Read-Host 'Full path to the trusted Fahmak V1 ZIP'
& $p -m ai.src.speech.install_adapter $archive
```

`install(archive, dest=DEFAULT_ADAPTER)` extracts into a new destination and
returns None. It refuses an existing directory (`FileExistsError`). Invalid
configuration, missing weights or unsafe paths can raise `ValueError`.
Check for `adapter_config.json`, `adapter_model.safetensors`, `processor_config.json`,
`tokenizer.json` and `tokenizer_config.json` before loading.

### 3. Cache the base and run offline

Use the same OS account and Hugging Face cache for setup and inference.
The first load needs internet access and disk space for about 3.24 GB of
base weights plus metadata. The service uses the model ID without a pinned
revision. The verified snapshot was `b12b09bc6601f2116410ccc9716596de0301c24a`.

```powershell
$p = 'ai/.venv-speech/Scripts/python.exe'
& $p -c "from ai.src.speech.speech_service import SpeechService; s=SpeechService(); s.load(); print(s.device, s.adapter_tensor_count)"
$audio = Read-Host 'Absolute path to an authorized, de-identified recording'
& $p -m ai.src.speech.demo --offline $audio
```

Expect a device name and 160 tensors, then a JSON draft. The demo prints
the transcript. Use a private terminal. If offline loading fails, check
the adapter directory and warm the cache online under the worker account.

## Backend integration

Run the examples from the repository root using the speech interpreter.
Use a persistent worker and run blocking calls outside the async request
loop. Each instance serializes model access with a lock. Multiple instances
consume additional memory.

```python
from pathlib import Path
from ai.src.speech.speech_service import SpeechService
from ai.src.speech.semantic_validation import confirm_question

speech = SpeechService(local_files_only=True)
speech.load()  # once at startup

def receive_question(server_file: Path) -> dict:
    return speech.process_audio(server_file)

def finish_review(saved_draft: dict, reviewed_text: str, explicit_event: bool) -> dict:
    # The backend must authenticate the questioner and check the draft revision first.
    return confirm_question(reviewed_text, explicit_event, draft=saved_draft)
```

### Inputs and public API

Accept one nonempty question of **at most 30 seconds**. Stage an authorized
upload as a server-owned local file. WAV, OGG/Opus, MP3, FLAC, M4A and WebM
are examples where the installed FFmpeg supports the codec. There is no
extension allowlist in the worker. Enforce upload size and formats in the
backend. Never pass arbitrary client paths, URLs or playlists.

| API | Inputs and result |
|---|---|
| `SpeechService(adapter_path=DEFAULT_ADAPTER, local_files_only=False)` | Local adapter directory and base cache policy. Creates a lazy worker. |
| `load()` | Loads and checks the model once. Returns None. Repeated calls reuse it. |
| `transcribe_raw(audio_path)` | Local path string or Path. Returns a stripped Arabic transcript string without correction. |
| `process_audio(audio_path, call_llm=None)` | Transcribes once and returns the review dictionary below. |
| `review_transcript(raw, model, call_llm=None)` | Accepts transcript and model label strings. Returns the same draft structure for another ASR engine. |
| `decode_audio(path)` | Takes a Path. Returns mono 16 kHz little-endian float32 PCM bytes. |
| `verify_adapter(model, path)` | Takes the loaded PEFT model and adapter Path. Returns the verified tensor count. |
| `suggest_medical_correction(text)` | Returns a dictionary containing raw_text, suggestions and ambiguous. |
| `decide_correction(result)` | Converts that dictionary to a rules decision with preview text and confirmation flags. |
| `validate_semantics(raw_text, suggestions, call_llm)` | Accepts a string, list of candidate strings and callback. Returns a decision, reason, raw and preview text, suggestions and review flags. |
| `confirm_question(text, confirmed, *, draft=None)` | Requires nonblank final text and the literal boolean True. Pass the server-held draft to retain raw_text and enforce clarification. Returns a new dictionary. |

### Example review

This example runs without audio or a model download.

```python
from ai.src.speech.speech_service import review_transcript

draft = review_transcript("أخدت ألويتك الصبح ولا لسه؟", "fahmak-v1")
assert draft["requires_confirmation"] and not draft["can_generate_options"]
```

```json
{
  "raw_text": "أخدت ألويتك الصبح ولا لسه؟",
  "text": "أخدت أدويتك الصبح ولا لسه؟",
  "decision": "CORRECTION_SUGGESTED",
  "suggestions": ["أخدت أدويتك الصبح ولا لسه؟"],
  "ambiguous": false,
  "requires_confirmation": true,
  "can_generate_options": false,
  "confirmed": false,
  "language": "ar",
  "model": "fahmak-v1",
  "validation_mode": "rules"
}
```

Show the original alongside the preview. Let the questioner accept, edit
or re-record. After an explicit confirmation of the suggested wording,
`finish_review` returns the following object.

```json
{
  "text": "أخدت أدويتك الصبح ولا لسه؟",
  "language": "ar",
  "confirmed": true,
  "requires_confirmation": false,
  "can_generate_options": true,
  "raw_text": "أخدت ألويتك الصبح ولا لسه؟"
}
```

The helper trims whitespace. With a draft, unchanged `CLARIFY` text is
rejected. Without a draft, that check and the original transcript are lost.
Only a successful, current review may reach answer generation.

### Error handling

| Failure | Backend action |
|---|---|
| Missing recording (`FileNotFoundError`) | Request a new upload. |
| Invalid, empty, silent or overlong audio (`ValueError`) | Ask for a shorter, audible recording. |
| Decode timeout (`TimeoutError` after 60 seconds) | Offer retry and discard the temporary file. |
| Missing FFmpeg, model files, incompatible adapter or cache failure | Fail worker readiness. Inspect setup privately. Startup can raise RuntimeError, OSError or ValueError. |
| Invalid confirmation (`ValueError`) | Keep the draft blocked and prompt for review. |

Handle startup separately from uploads so a mismatched adapter is never
reported as a bad recording.

## Medical Context Correction

Each regular expression runs against the original transcript. The module
deduplicates full-sentence candidates without chaining substitutions.
These examples come from the automated tests.

| Original | Candidate | Default decision |
|---|---|---|
| أخدت ألويتك الصبح ولا لسه؟ | أخدت أدويتك الصبح ولا لسه؟ | CORRECTION_SUGGESTED |
| بتحس حالك كلكان؟ | بتحس حالك قلقان؟ | CORRECTION_SUGGESTED |
| وين بتحس بالرجعة هلا؟ | وين بتحس بالوجع هلا؟ | CLARIFY |
| أحسن ولا أسود؟ | أحسن ولا أسوأ؟ | CLARIFY |
| بدك أساعدك تروح الحمام؟ | None | NO_KNOWN_CORRECTION |

One unambiguous candidate becomes preview text. Empty text, multiple
candidates or any uncertain rule keep the original and trigger clarification.
A missing match says nothing about transcript accuracy. Always verify
negation, medication names, doses, symptoms, body locations and alternatives.

## Semantic Validation

**No external LLM has been configured or tested.** The callback is optional.
Without it, review uses local rules. Blank, ambiguous or multiple-candidate
inputs bypass the callback even when supplied.

A future provider wrapper must accept two positional strings, the system
prompt and JSON containing `transcript` and `candidates`. Return a dictionary
or JSON string with `decision`, `corrected_text` and `reason`. The following
test double illustrates the interface without sending any data.

```python
import json
from ai.src.speech.speech_service import review_transcript

def example_validator(system_prompt, user_json):
    payload = json.loads(user_json)
    return {"decision": "KEEP", "corrected_text": payload["transcript"],
            "reason": "Local demonstration only."}

preview = review_transcript("بدك مي؟", "fahmak-v1", call_llm=example_validator)
assert preview["validation_mode"] == "callback"
assert not preview["can_generate_options"]
```

Replace the test double with the approved wrapper and pass it as
`speech.process_audio(server_file, call_llm=approved_wrapper)`. Set provider
timeouts inside the wrapper. Offline model loading does not isolate callback
traffic. Obtain permission before sharing any transcript.

- **KEEP** preserves the original even if the callback returns different text.
- **CORRECT** accepts only an exact local candidate as the preview.
- **CLARIFY** retains the original. Exceptions, malformed JSON, unknown
  decisions and unsupported edits also fall back to clarification.

Callback drafts include `reason`. The mode `callback` records the attempted
route, even on failure. No decision grants generation permission.

## Testing

From the repository root, run the following in PowerShell. Supply an
authorized, de-identified recording of up to 30 seconds for full inference.

```powershell
$env:FAHMAK_VERIFY_MODEL = '1'
$env:FAHMAK_TEST_AUDIO = Read-Host 'Absolute path to the test recording'
Push-Location ai
try {
    .venv-speech/Scripts/python.exe -m unittest discover -s tests -p '*whisper*.py' -v
} finally {
    Pop-Location
    Remove-Item Env:FAHMAK_VERIFY_MODEL, Env:FAHMAK_TEST_AUDIO -ErrorAction SilentlyContinue
}
```

| Test configuration | Coverage |
|---|---|
| Neither variable set | 16 tests run, installed-model test skipped |
| Only FAHMAK_VERIFY_MODEL=1 | 17 tests including offline model loading and tensor count |
| Both variables set | Same 17 tests plus audio inference assertions inside the model test |

**Local result: 17 passed, zero skipped with both variables set.** The
suite covers correction rules, malformed validator output, invented doses,
explicit confirmation, decoding limits, FFmpeg resampling, missing adapter
files and model loading. The end-to-end check used the base model's public
Arabic recording [samples/1.wav](https://huggingface.co/oddadmix/whisper-large-v3-turbo-arabic-dialectal-v2/blob/b12b09bc6601f2116410ccc9716596de0301c24a/samples/1.wav).
It verified a nonempty transcript and blocked generation. It did not score
accuracy. Transformers warned about mixed generation settings and token
limits. The 96-token limit took precedence.

**Local end-to-end evaluation on the team's Palestinian medical recordings
is pending.** The earlier pilot metrics describe the training experiment.

## Privacy and safety

- Keep weights, caches, audio, transcripts, patient information, private
  archives and credentials out of Git. Check staged files before every commit.
- Delete temporary audio after processing. Keep transcripts, paths, provider
  payloads and internal errors out of logs.
- Authenticate the questioner, bind each review to a draft revision and
  invalidate approval after edits. Never trust client-supplied eligibility
  flags or treat an ASR prediction as a confirmed medical question.

## Limitations and next steps

1. Dialect errors can change clinical meaning. Review failures on authorized
   Palestinian recordings and measure word, character and critical-term errors.
2. Four speakers and a short pilot limit generalization. Reserve independent
   speakers for final testing and keep their recordings out of model selection.
3. CPU inference can be slow. Measure latency on target hardware and verify
   GPU operation before promising real-time responses.
4. Evaluate the selected validator on ambiguous and meaning-changing edits.
   Preserve explicit review when connecting downstream answer generation.
