# Fahmak Speech AI

## 1. Overview

Fahmak supports augmentative and alternative communication in healthcare conversations. The Speech AI module turns a spoken Arabic question into a draft the questioner can review. Its pilot adaptation and correction rules focus on Palestinian Arabic medical speech. After the questioner confirms the wording, the backend can pass it to downstream AI modules.

## 2. Model Architecture

Fahmak V1 loads the pretrained Whisper Large V3 Turbo Arabic Dialectal V2 base and applies the team's LoRA adapter at inference. The pilot archive's `adapter/adapter_config.json` identifies the exact base as `oddadmix/whisper-large-v3-turbo-arabic-dialectal-v2`. The pilot used this model for its existing Arabic dialect adaptation and measured it on Palestinian development recordings before fine-tuning.

LoRA freezes the base weights and learns low-rank updates to selected attention projections. Fahmak V1 uses rank 8, alpha 16, dropout 0.05, and the `q_proj` and `v_proj` projections. Both the base weights and the trained adapter are required. On load, the [speech service](speech_service.py) checks the adapter configuration, processor compatibility and active LoRA weights.

## 3. Custom Dataset and Fine-Tuning

The team fine-tuned the pretrained base for three epochs in a Google Colab Tesla T4 pilot. The custom corpus contains **124 recordings of Palestinian medical questions** from **four speakers**, totaling approximately **5.56 minutes**. Three speakers contributed 94 training recordings. A separate speaker contributed all 30 pilot validation recordings.

| Epoch | Training loss | Validation loss |
| ---: | ---: | ---: |
| 1 | 0.3602 | 0.2350 |
| 2 | 0.3069 | 0.2103 |
| 3 | 0.2350 | 0.1881 |

Epoch 3 had the lowest validation loss and supplied the pilot checkpoint. The split and loss values come from `manifest.csv`, `pilot_config.json` and `training_history.csv` in the private pilot archive. See the [training notes](../../docs/WHISPER_INTEGRATION.md#dataset-and-training) for optimization and decoding settings.

## 4. Processing Pipeline

```mermaid
flowchart TD
    A["Local audio input"] --> W["FFmpeg decode and Fahmak V1 recognition"]
    W --> M["Medical Context Correction"]
    M -->|"Eligible draft with callback"| S["Semantic Validation callback"]
    M -->|"Rules decision"| D["Review draft"]
    S --> D
    D --> R["Questioner reviews or edits in backend UI"]
    R -->|"Explicit approval"| C["Question confirmation via confirm_question"]
    R -->|"Record again"| A
    C --> T["Confirmed question text"]
    T -.-> G["Downstream intent classification and answer generation"]
    P["Future team-selected LLM wrapper"] -.-> S
```

The Python module implements decoding, ASR, correction rules, the optional callback and the confirmation guard. The backend still needs to wire the review UI, a provider callback when selected, and downstream consumers.

## 5. Installation and Setup

Run PowerShell from the repository root with `uv` available. Use a dedicated 64-bit Python 3.12 environment because the speech worker has its own Transformers and PEFT pins.

```powershell
uv venv --python 3.12 ai/.venv-speech
uv pip install --python ai/.venv-speech/Scripts/python.exe -r ai/requirements-whisper.txt
uv pip check --python ai/.venv-speech/Scripts/python.exe
& .\ai\.venv-speech\Scripts\Activate.ps1
$p = 'ai/.venv-speech/Scripts/python.exe'
& $p -c "import torch; print(torch.__version__, torch.cuda.is_available())"
& $p -c "import shutil, subprocess, imageio_ffmpeg as f; subprocess.run([shutil.which('ffmpeg') or f.get_ffmpeg_exe(), '-version'], check=True)"
```

Installing the [speech requirements](../../requirements-whisper.txt) also installs the Windows FFmpeg fallback via `imageio-ffmpeg`. A system `ffmpeg.exe` on PATH takes precedence. If PowerShell blocks activation, run commands with `& $p` directly after setting the path above. The service automatically uses CUDA with FP16 when PyTorch reports CUDA available, or CPU with FP32 otherwise. For GPU deployments, install a CUDA-enabled PyTorch build compatible with the host's NVIDIA driver and verify the availability check prints `True`.

Request the trusted `fahmak_lora_pilot.zip` from the Speech AI team through a private project channel. On a fresh machine, run the [installer](install_adapter.py) and warm the base cache online under the worker's OS account.

```powershell
$archive = Read-Host 'Full path to fahmak_lora_pilot.zip'
& $p -m ai.src.speech.install_adapter $archive
& $p -c "from ai.src.speech.speech_service import SpeechService; s = SpeechService(); s.load(); print(s.device, s.adapter_tensor_count)"
```

The installer refuses an existing destination. It defaults to `ai/models/fahmak_v1/adapter/`, which must contain `adapter_config.json`, `adapter_model.safetensors`, `processor_config.json`, `tokenizer.json` and `tokenizer_config.json`. The load command downloads or reuses the exact base model and should report 160 active adapter tensors. Allow about 3.24 GB for the base weights plus metadata. The service uses the model ID without pinning a revision.

No environment variables are required for normal operation. If you set `HF_HOME` to use a custom Hugging Face cache, use the same setting during warm-up and inference. Choose `SpeechService(local_files_only=True)` or demo `--offline` after populating the cache. The [AI Git ignore rules](../../.gitignore) exclude the adapter directory, LoRA ZIP, weight files and recordings. Keep the Hugging Face cache and private artifacts outside version control.

## 6. How to Use the Speech Module

Run this example from the repository root after setup. Save the block as a UTF-8 file named `speech_example.py` in the repository root and run `& $p -X utf8 ./speech_example.py`. Use an authorized, de-identified audio file and a private terminal.

```python
from pathlib import Path

from ai.src.speech.semantic_validation import confirm_question
from ai.src.speech.speech_service import SpeechService


def review_question(speech: SpeechService, audio_path: Path) -> str | None:
    draft = speech.process_audio(audio_path)
    print("Original transcript:", draft["raw_text"])
    print("Review preview:", draft["text"])
    for suggestion in draft["suggestions"]:
        print("Candidate:", suggestion)

    if draft["decision"] == "CLARIFY":
        print("Edit the unclear wording or stop and record again.")
    edited = input("Enter the final wording, or leave blank to use the preview: ")
    reviewed_text = edited if edited.strip() else draft["text"]
    approved = input("Type yes to confirm this wording: ").strip().lower() == "yes"
    if not approved:
        return None

    confirmed = confirm_question(reviewed_text, approved, draft=draft)
    return confirmed["text"]


if __name__ == "__main__":
    speech = SpeechService(local_files_only=True)
    speech.load()
    audio = Path(input("Local audio file: ").strip())
    try:
        downstream_input = review_question(speech, audio)
    except (FileNotFoundError, TimeoutError, ValueError) as error:
        print(error)
    else:
        if downstream_input is not None:
            # Supply this string to your downstream integration.
            print("Confirmed question for downstream processing:", downstream_input)
```

Create one service per long-lived worker, call `load()` once at startup and reuse it across requests. `load()` returns `None`. `process_audio(audio_path, call_llm=None)` takes a local string or `Path` and returns a draft dictionary. Use its `raw_text` to access the original without running inference twice. For ASR-only callers, `transcribe_raw(audio_path)` returns a stripped transcript string. `confirm_question(text, confirmed, *, draft=None)` returns a new dictionary on success.

## 7. JSON Response Contract

The API returns Python dictionaries that the backend can serialize to JSON. The service has no HTTP response envelope.

| Draft field | JSON type | Meaning and values |
| --- | --- | --- |
| `raw_text` | string | Original transcript, possibly empty. |
| `text` | string | Preview. Raw text for keep, no-match and clarify decisions, or a selected local candidate for a correction. |
| `decision` | string | Rules use `NO_KNOWN_CORRECTION`, `CORRECTION_SUGGESTED` or `CLARIFY`. Callback uses `KEEP`, `CORRECT` or `CLARIFY`. |
| `suggestions` | array of strings | Deduplicated full-text rule candidates, possibly empty. |
| `ambiguous` | boolean | Whether an uncertain rule matched. A blank transcript, multiple candidates or callback failure can cause `CLARIFY` with this field set to `false`. |
| `requires_confirmation` | boolean | Always `true` for a draft. |
| `can_generate_options` | boolean | Always `false` for a draft. |
| `confirmed` | boolean | Always `false` for a draft. |
| `language` | string | Always `ar`. |
| `model` | string | `fahmak-v1` from `process_audio`. The lower-level `review_transcript` uses its supplied model label. |
| `validation_mode` | string | `rules` for local decisions or `callback` when the callback was attempted. |
| `reason` | string, optional | Present only in callback mode. May be empty or contain a validator or fallback explanation. |

Successful transcription with no known correction. Present the wording for review.

```json
{
  "raw_text": "بدك مي؟",
  "text": "بدك مي؟",
  "decision": "NO_KNOWN_CORRECTION",
  "suggestions": [],
  "ambiguous": false,
  "requires_confirmation": true,
  "can_generate_options": false,
  "confirmed": false,
  "language": "ar",
  "model": "fahmak-v1",
  "validation_mode": "rules"
}
```

Suggested correction. Show the original and candidate so the questioner can choose or edit the wording.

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

Ambiguous transcript. Ask the questioner to edit or re-record. The helper rejects confirmation of the unchanged original when passed the draft.

```json
{
  "raw_text": "وين بتحس بالرجعة هلا؟",
  "text": "وين بتحس بالرجعة هلا؟",
  "decision": "CLARIFY",
  "suggestions": ["وين بتحس بالوجع هلا؟"],
  "ambiguous": true,
  "requires_confirmation": true,
  "can_generate_options": false,
  "confirmed": false,
  "language": "ar",
  "model": "fahmak-v1",
  "validation_mode": "rules"
}
```

An invalid or unavailable validator produces an eligible draft with `decision` set to `CLARIFY`, `validation_mode` set to `callback`, and `reason` set to `Invalid or unavailable validator.` The preview stays equal to the original. A missing audio file instead raises `FileNotFoundError("Recording unavailable.")`, and a malformed file can raise `ValueError("Unable to decode recording.")`. The backend defines its own error JSON for those exceptions.

Successful confirmation returns the following fields. `text` is the trimmed final string, `language` is `ar`, and the three flags have the fixed values shown. `raw_text` is included when the caller supplies a draft.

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

## 8. Medical Context Correction

The [correction layer](medical_correction.py) applies six context-sensitive regular expressions to the original transcript and deduplicates their full-question candidates. A single unambiguous candidate becomes the preview by default. Blank input, uncertain rules and multiple candidates require clarification.

| Raw transcription | Suggested correction |
| --- | --- |
| أخدت ألويتك الصبح ولا لسه؟ | أخدت أدويتك الصبح ولا لسه؟ |
| بتحس حالك كلكان؟ | بتحس حالك قلقان؟ |

`raw_text` preserves what the model recognized and `text` is the wording presented for review. Candidates should preserve the intended question, including negation, medications, doses and symptoms. The rules propose local repairs and every suggestion requires explicit review before it can become the final wording.

## 9. Backend Integration

1. Stage one audible question of up to 30 seconds as an authorized, server-owned local file. FFmpeg decodes supported formats to mono 16 kHz PCM. Enforce upload limits in the backend and clean up temporary audio after processing.
2. Warm up the worker at startup so model failures surface during readiness checks. Call `speech.process_audio(server_file)` outside the async event loop. An instance serializes model access and can be reused by multiple requests.
3. Store the draft server-side and associate it with the authenticated questioner and its revision. Display the original and preview, and use `decision` to prompt for edits or a new recording when clarification is required.
4. After explicit approval of the current wording, call `confirm_question(reviewed_text, confirmed, draft=saved_draft)`. The helper requires the literal boolean `True` and nonblank text. Reject stale approvals and invalidate approval on subsequent edits.
5. Pass the returned `text` to intent classification or answer generation only after successful confirmation. Evaluate eligibility from the server-side result.

| Failure | Backend action |
| --- | --- |
| Missing staged file | Request a fresh upload. |
| Undecodable, empty, silent, nonfinite or overlong audio | Ask for an audible recording of at most 30 seconds. |
| Decode timeout after 60 seconds | Allow retry. |
| Missing or incompatible model, dependency or cache | Keep the worker unavailable and troubleshoot deployment. |
| Invalid confirmation | Keep the draft pending and ask the questioner to review again. |

The [Semantic Validation interface](semantic_validation.py) accepts a callable via `process_audio(audio_path, call_llm=wrapper)`. The wrapper receives two positional strings, a system prompt and JSON with `transcript` and `candidates`. It returns a dictionary or JSON string containing `decision`, `corrected_text` and `reason`. `KEEP` and `CLARIFY` preserve the original, while `CORRECT` must select an exact local candidate. Failures fall back to clarification. Blank input, uncertain rule matches and multiple candidates bypass the callback. The selected LLM can be wired through this interface once the team chooses a provider and configures transcript handling and timeouts. See the [callback example](../../docs/WHISPER_INTEGRATION.md#semantic-validation).

## 10. Evaluation and Results

Word error rate (WER) and character error rate (CER) count substitutions, deletions and insertions relative to the number of reference words or characters. Lower values indicate fewer errors. Inference latency is elapsed time for a recording in the benchmark. The accelerator timings below describe the recorded Colab run.

| Baseline model | Split | Hardware | Corpus WER | Corpus CER | Mean latency | Median latency |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| Arabic Dialectal V2 base | Development, 10 recordings | Tesla T4 | 28.57% | 10.13% | 0.374 s | 0.375 s |

The baseline archive `whisper_baseline_reports.zip` contains one measured model in its development summary. The evaluation notebook describes a possible stock Whisper comparison, but the available report supplies no result for that model.

| Model | Split | Hardware | Corpus WER | Corpus CER |
| --- | --- | --- | ---: | ---: |
| Arabic Dialectal V2 base | Pilot validation, 30 recordings | Google Colab Tesla T4 pilot | 23.65% | 5.95% |
| Fahmak V1 with LoRA | Same pilot validation recordings | Google Colab Tesla T4 pilot | 20.27% | 5.22% |

The pilot archive's `validation_comparison.csv` reports the before-and-after scores. The validation speaker was held out from training and the split was used to select the checkpoint. The pilot comparison reports WER and CER only. Further evaluation on independent speakers is needed to estimate recognition quality in deployment.

## 11. Testing

From the repository root, run the [speech test suite](../../tests/test_whisper_speech_logic.py) with its expected working directory.

```powershell
Push-Location ai
try {
    & ./.venv-speech/Scripts/python.exe -m unittest discover -s tests -p '*whisper*.py' -v
} finally {
    Pop-Location
}
```

The default run passed 16 tests and skipped the opt-in model test. Tests cover local rules, callback guardrails, explicit confirmation, FFmpeg decoding and resampling, duration limits and incomplete adapter handling. Set `FAHMAK_VERIFY_MODEL=1` before the command to verify offline loading and the tensor count. Also set `FAHMAK_TEST_AUDIO` to an authorized local recording to exercise end-to-end inference within that test. The [integration guide](../../docs/WHISPER_INTEGRATION.md#testing) records 17 passes with both variables set. The inference assertion checks for a nonempty draft with generation blocked. Recognition accuracy is measured separately.

Run the [demo](demo.py) with a custom, authorized file after cache warm-up.

```powershell
$p = 'ai/.venv-speech/Scripts/python.exe'
$audio = Read-Host 'Full path to an audio file of at most 30 seconds'
& $p -X utf8 -m ai.src.speech.demo --offline $audio
```

The demo prints the draft as JSON. Omit `--offline` to allow Hugging Face downloads.

## 12. Troubleshooting

| Symptom | Resolution |
| --- | --- |
| FFmpeg missing or fails to launch | Run the FFmpeg check in setup. Install the speech requirements for the bundled fallback. If PATH points to a broken system executable, fix that installation or PATH. |
| Missing LoRA adapter | Install the trusted archive and check the five required files. The installer refuses to overwrite a destination. |
| Wrong base model or processor | Compare the adapter metadata with the exact base ID above and reinstall from the matching pilot archive in a fresh destination. |
| CUDA unavailable | Check `torch.cuda.is_available()`, the NVIDIA driver and the installed PyTorch build. CPU fallback is automatic. |
| Python import fails | Use the speech environment and install `requirements-whisper.txt`. Run repository-root examples from the root and tests from `ai/`. |
| CPU inference is slow | Reuse a warm service, measure latency on the deployment machine and use a CUDA worker where available. |
| Invalid audio or no speech | Confirm that the file is accessible and decodable. Record one audible question of at most 30 seconds. |
| Hugging Face download or offline cache failure | Check network access, free space and cache permissions. Warm the base online under the worker account with the same `HF_HOME`, then retry offline. |

## 13. Current Limitations and Future Improvements

The pilot spans four speakers and a small set of medical questions. Palestinian dialect recognition errors remain, and a rule with no match gives no accuracy signal. CPU inference can be slow. The team still needs to measure deployment latency and test the integrated pipeline on authorized Palestinian recordings, including independent speakers and errors on medically significant terms.

Expand the training corpus across speakers and recording conditions, retain an independent test set, and evaluate the future LLM-based Semantic Validation wrapper on ambiguous questions and meaning-changing edits. Fahmak V1 remains a research pilot and has not been clinically validated.
