# Fahmak Speech AI

## 1. Overview

Fahmak supports augmentative and alternative communication in healthcare conversations. The Speech AI module turns a spoken Arabic question into a draft the questioner can review. Its pilot adaptation and experimental review focus on Palestinian Arabic medical speech. After the questioner confirms the wording, the backend can pass it to downstream AI modules.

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

## 4. Experimental review pipeline

The six regexes from the pilot now live only in [legacy_baseline.py](legacy_baseline.py).
They were designed around observed errors. Historical regression hits measure coverage of
those examples. They cannot establish generalization. The runtime imports none of them.

1. The original 16 kHz, mono, 30-second decoder and verified LoRA remain in
   [SpeechService](speech_service.py). The fast path uses greedy Arabic transcription.
   The experimental path requests generation scores with the same greedy settings.
2. [Evidence](evidence.py) aligns the generated suffix with the selected tokens.
   Log probabilities are conditional on audio, previous tokens and decoder constraints.
   They are uncalibrated. A top-two margin at or below 1.5 nats triggers an additional
   three-beam decode unless the sequence reached 96 steps or lacks EOS.
   Runner-up probes replace one token while retaining the later greedy suffix. These
   probes can break Arabic byte sequences or words. Only the complete second decode
   can support an edit. Offsets are Unicode code points in the stripped raw string,
   end exclusive. There are no audio timestamps or independent acoustic likelihoods.
3. [Local inference](local_model.py) starts a private authenticated loopback llama.cpp
   worker in offline mode and reuses it for a batch. It sends the full transcript,
   uncertain positions and competing decode as untrusted JSON. The zero-shot prompt
   contains no historical pairs. Greedy schema-constrained Qwen proposes wording.
   A 30-second socket timeout bounds stalled inference. The worker closes on exit.
4. [Validation](semantic_validation.py) computes edits independently. Missing scores,
   truncated output, invalid model replies, unavailable inference, timeouts and unresolved
   disagreement lead to CLARIFY. KEEP requires unchanged wording. CORRECT requires one
   minimal edit supported by the competing decode and equivalent under Unicode NFC,
   Arabic presentation-form expansion or tatweel removal. This deliberately narrow
   check preserves letters, diacritics, digits, boundaries and order. Even a plausible
   novel word proposed by Qwen and Whisper goes to CLARIFY for human review.
   It might change a name, drug, dose, timing, symptom, severity, side, location,
   negation scope, alternative or intent. This gate cannot detect a shared recognition
   error in unchanged wording.
5. Shadow mode always leaves `text` equal to `raw_text`. An experimental caller can set
   `shadow=False` to display an accepted correction. No automatic production changes.
   Both modes keep `confirmed=False`, `requires_confirmation=True` and
   `can_generate_options=False`. Use `confirm_question(text, True, draft=draft)`
   only after the questioner actually confirms. Unchanged CLARIFY requires recording
   again or editing. Send only that confirmed result to existing routing, intent
   classification and answer generation. No backend routes or release logic changed.

### Draft fields

`raw_text` always retains the original decoded string. `proposed_text` is untrusted
model output or null. `edits` describes that proposal, including rejected changes.
`corrected_text` is the independently validated candidate and falls back to raw.
`text` is the authoritative draft. `available_asr_evidence`, `decision`, `reason_code`,
`validation_mode`, `reason`, `suggestions`, `ambiguous`, `model` and `language` accompany
the confirmation flags. The legacy names NO_KNOWN_CORRECTION and CORRECTION_SUGGESTED
remain in B. Without a callback, `process_audio` uses fast decoding and returns raw
with CLARIFY for missing evidence. Use `transcribe_raw` for ASR alone. The original
[integration notes](../../docs/WHISPER_INTEGRATION.md) describe the pilot branch.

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

## 6. Run offline

From this worktree root, the existing speech interpreter and adapter can be reused
read-only. The isolated binaries and weights below are ignored by Git. On another
machine use the environment and adapter from section 5. Place a verified
[llama.cpp b13753](https://github.com/ggml-org/llama.cpp/releases/tag/b13753)
Windows x64 Vulkan archive's extracted files under `.local/vk`. Save the
[Qwen3-4B-Instruct-2507 Q4_K_M GGUF](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/tree/a06e946bb6b655725eafa393f4a9745d460374c9)
as `.local/q4.gguf`. Its SHA-256 is
`3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597`.
Check device numbering on each host. This laptop reports Vulkan1 for the RTX 4050.
The separate CPU build in `.local/bin` and [Qwen3-0.6B Q4_K_M](https://huggingface.co/unsloth/Qwen3-0.6B-GGUF/tree/50968a4468ef4233ed78cd7c3de230dd1d61a56b)
at `.local/q.gguf` are the explicit lightweight configuration if only --adapter
is supplied. A failed launch never selects another model. Weights occupy about
2.50 GB or 397 MB respectively, plus inference buffers. Whisper needs its own
memory. CPU-only Torch uses FP32 here. Allow headroom for both processes.

```powershell
$p = '../Fahmak/ai/.venv-speech/Scripts/python.exe'
$adapter = '../Fahmak/ai/models/fahmak_v1/adapter'
$env:PYTHONIOENCODING = 'utf8'
$env:HF_HUB_OFFLINE = '1'
$env:OMP_NUM_THREADS = '4'
.local/vk/llama-server.exe --list-devices
$cfg = @('--adapter',$adapter,'--server','.local/vk/llama-server.exe','--gguf','.local/q4.gguf','--device','Vulkan1')
& $p -B -m ai.src.speech.demo @cfg .local/test0.wav
```

Replace the ignored synthetic smoke file with an authorized recording. Pass several
paths for one warm worker or append `--experimental` for direct validated review.
The JSON output includes startup and per-recording times in seconds. Treat transcripts,
proposals and logs as sensitive. Keep all local output out of Git.

## 7. Comparative protocol

Keep the training corpus, development set, historical pilot and synthetic regression
fixtures separate from final recordings. A data steward should verify disjoint speakers,
audio and questions, consent, independent native Palestinian Arabic transcription and
adjudication before release. Include correct speech, unfamiliar syntax and errors,
dialect variation, negation, quantities, medications and anatomy. Freeze before seeing
final errors. Run once and record host, FFmpeg version and available memory. Use a
fresh cohort after any tuning. The code cannot establish independence from a flag.

```powershell
& $p -B -m ai.src.speech.evaluate freeze @cfg
& $p -B -m ai.src.speech.evaluate run @cfg --manifest .local/final.jsonl
& $p -B -m ai.src.speech.evaluate score
```

Each UTF-8 JSONL row needs a unique `id`, local `audio` path, `reference`, `split`
equal to `final` and `independently_reviewed` equal to true. The lock fingerprints
speech source, package versions, cached base weights and configs, adapter, device,
GGUF, server and adjacent DLLs. Defaults use exclusive creation for
`.local/frozen.json` and `.local/results.jsonl`. The model never receives references.
Keep original results private. For semantic scoring, blind and randomize each system's
text against audio and reference for two qualified independent reviewers. Adjudicate
differences. Add a `review` object with boolean `preserved` and `critical_change` to
each A/B/C result in a copy and pass it via `score --results .local/reviewed.jsonl`.
Preservation requires the same meaning and intent as spoken. A critical change alters
a medically significant fact, polarity, dose, timing, side, symptom or response choice.
Missing reviews leave rates null.

A uses fast greedy ASR. B adds the six historical rules to A. C independently decodes
the same file with diagnostics and checks agreement with A before scoring validated
`corrected_text`. Unaccepted proposals stay separate. A failure scores empty for all
three. C failure or clarification retains A. All attempts count, including failures.
Latency excludes startup and includes failures. B uses A time plus rule time.
C includes selective beam and local review. Report median and nearest-rank P95.
Order and caching may influence timings.

Corpus WER/CER divide summed Levenshtein distance by summed reference length in
whitespace words or Unicode characters including spaces. Raw uses literal text.
Normalized uses NFC, removes tatweel and U+064B–065F and U+0670 marks, replaces
punctuation by spaces and collapses whitespace. Exact contiguous word edits use
SequenceMatcher with raw offsets and replacement tokens. Precision divides matched
edits by applied edits and recall by required edits. Overcorrection divides changed
exactly correct inputs by all exactly correct inputs. Clarification and adjudicated
semantic rates use all samples. Undefined fractions are null. No held-out conclusions
can be drawn from the unit fixtures or pilot split.

## 8. Historical Whisper fine-tuning results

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

## 9. Testing and experimental observations

```powershell
$env:PYTHONPATH='ai'
& $p -B -m unittest discover -s ai/tests -p 'test_*speech*.py'
$env:FAHMAK_VERIFY_MODEL='1'
$env:FAHMAK_ADAPTER=$adapter
$env:FAHMAK_REAL_DEMO='.local/test0.wav'
$env:LLAMA_SERVER='.local/vk/llama-server.exe'
$env:QWEN_GGUF='.local/q4.gguf'
$env:LLAMA_DEVICE='Vulkan1'
& $p -B -m unittest discover -s ai/tests -p 'test_*speech*.py'
```

Default tests include mock replies, decoder tensors, legacy regression examples and
FFmpeg. The two opt-in tests exercise adapter loading and actual offline model review.
The test audio must contain speech short enough to avoid the truncation guard.

**Independent final evaluation pending, n = 0.** No reviewed independent recordings
were provided. We have yet to demonstrate any improvement in WER or CER
from contextual correction. Section 8 reports only the earlier Whisper fine-tuning
experiment. Clinical safety and deployment readiness remain unverified.

On this i7-13650HX host with 16 GiB RAM, CPU Torch 2.16.0, Transformers 5.24.1
and a 6 GB RTX 4050, the CPU 0.6B demo with synthetic eSpeak NG Arabic audio
took 26.45 s startup, 52.18 s ASR including beam and 1.03 s review. For spoken
“مرحبا كيف حالك؟” the raw text was “مرحبا كيفا حاليك.” and Qwen returned KEEP.
This missed the error. A separate synthetic clip reached the 96-step limit with
repetition. These are engineering observations only. All 160 adapter tensors verified.

With Qwen3-4B-Instruct-2507 Q4_K_M offloaded to Vulkan1, the same synthetic
recording took 48.66 s startup and 66.58 s processing (54.90 s for Whisper
and 11.68 s for review). Greedy produced the same text. Thirteen steps had
aligned scores, four had narrow margins, and the extra beam search found no
different full sentence. Qwen returned CLARIFY and omitted the final period
in its response. The draft kept the full raw text. These first-request times
include cold effects and variable memory pressure. They cannot rank the models.

In a separate engineering probe the real 4B model received four synthetic
transcripts with simulated competing hypotheses. It proposed two plausible
lexical repairs, gave one conflicting wording while asking for clarification
and kept one unchanged. Final decisions were three CLARIFY and one KEEP.
No real-audio CORRECT has been demonstrated. The validator's positive cases
are unit tests. Lexical automation needs independent validation on real speech.

The default run passed 29 tests with two opt-in skips. With the adapter,
synthetic audio and 4B worker enabled, all 31 tests passed in 52.015 s.
The installed Transformers build warned that output_scores may be ignored.
The real integration check verified nonempty aligned score output on this clip.
An engineering freeze succeeded. Reserve the final lock for the reviewed study.

## 10. Troubleshooting

| Symptom | Resolution |
| --- | --- |
| FFmpeg missing or fails to launch | Run the FFmpeg check in setup. Install the speech requirements for the bundled fallback. If PATH points to a broken system executable, fix that installation or PATH. |
| Missing LoRA adapter | Install the trusted archive and check the five required files. The installer refuses to overwrite a destination. |
| Wrong base model or processor | Compare the adapter metadata with the exact base ID above and reinstall from the matching pilot archive in a fresh destination. |
| CUDA unavailable | Check `torch.cuda.is_available()`, the NVIDIA driver and the installed PyTorch build. CPU fallback is automatic. |
| Python import fails | Use the speech environment and install `requirements-whisper.txt`. Run repository-root examples from the root and tests from the root. |
| CPU inference is slow | Reuse a warm service, measure latency on the deployment machine and use a CUDA worker where available. |
| Invalid audio or no speech | Confirm that the file is accessible and decodable. Record one audible question of at most 30 seconds. |
| Hugging Face download or offline cache failure | Check network access, free space and cache permissions. Warm the base online under the worker account with the same `HF_HOME`, then retry offline. |
