# Fahmak frontend

## Run locally

From the repository root on Windows:

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
npm.cmd run lint
npm.cmd run build
```

The application opens in Arabic, with one shared communication experience. It matches the published Fahmak Version 11 layout and uses local copies of its Shams artwork, pictograms and Cairo font. Hash routes let Vite serve the application without server-side route rewrites.

## Local integration

Run the backend using [the backend setup](../backend/README.md) on 127.0.0.1:8001.
Open http://127.0.0.1:5173/#/patient/ask. Use the same IP for both services.
The client defaults to http://127.0.0.1:8001/api/v1 and sends credentials with all requests.
Never put server credentials in frontend environment variables.

Enter text, allow microphone access, or upload a browser-decodable recording of at most 30 seconds and 10 MB. Audio is converted locally to mono PCM16 WAV at 16 kHz. Allow up to ten minutes for CPU transcription. Check the original and proposed text before submitting. Transcription drafts expire after five minutes. A confirmed eligible question may trigger a paid call when enabled on the server. Cancelling the wait cannot recall a submitted request.

Keep the question tab open during review. The client polls the session-bound result, never resubmitting the question. Decisions expire after ten minutes. In a separate browser profile, staff can open http://127.0.0.1:5173/#/staff/reviews and enter their independent reviewer credential at runtime. Refresh the queue to see new drafts. Lock it after use. No reviewer credential belongs in the patient session. Review is for the complete set of options, never for selecting an answer.

No fallback answers are generated on errors. Patient selections and history stay in tab memory. Only accessibility preferences persist. Use synthetic content only.

## Live integration on Windows

Use the repository root in each PowerShell window. This setup uses 64-bit Python 3.12, Git, uv, Node.js 24 or newer and Chrome. Use synthetic questions only. Keep weights, recordings, local environments and secrets out of Git.

For a new checkout, use the exact release branch and compare the two hashes with the release announcement before starting services. Avoid running Vite or the API from a different checkout.

```powershell
git clone --branch integration/final-frontend-live --single-branch https://github.com/wafaaa-ss/Fahmak.git Fahmak-live
Set-Location Fahmak-live
git rev-parse HEAD
git ls-remote origin refs/heads/integration/final-frontend-live
```

### Backend and speech

Choose one PyTorch build per environment. The CUDA configuration was exercised on an RTX 4050 with driver 581.86. Use the CPU choice on other machines without compatible NVIDIA support. Keep the Nabra interpreter separate.

```powershell
# CUDA choice
$target = "cuda"
$torch = "2.14.1+cu130"
$index = "https://download.pytorch.org/whl/cu130"

# For CPU instead, uncomment all three lines before continuing.
# $target = "cpu"
# $torch = "2.16.0+cpu"
# $index = "https://download.pytorch.org/whl/cpu"

uv venv --python 3.12 --seed ".venvs/backend-$target"
$p = ".venvs/backend-$target/Scripts/python.exe"
& $p -m pip install "torch==$torch" --index-url $index
& $p -m pip install -r backend/requirements-models.txt pytest nbformat openpyxl pandas
& $p -m pip check
& $p -c "import torch; print(torch.__version__, torch.cuda.is_available())"
```

For CUDA, confirm the last command reports True. The speech service automatically uses CUDA FP16 when available and CPU FP32 otherwise. The embedding model runs on CPU. Do not install the general AI training dependencies into this environment.

1. Obtain the trusted classifier from the team and place it at `ai/models/intent_classifier/intent_classifier.joblib`. Use the pinned scikit-learn 1.6.1.
2. Obtain the trained Fahmak V1 adapter privately. Run `& $p -m ai.src.speech.install_adapter "$HOME/Downloads/fahmak_lora_pilot.zip"` once, or set `FAHMAK_WHISPER_ADAPTER` in the private backend file to the complete adapter directory. Loading verifies the trained LoRA tensors.
3. With network access and offline mode disabled, populate the same user's Hugging Face cache. Keep the same cache settings at runtime.

```powershell
$env:HF_HUB_OFFLINE = "0"
& $p -c "from huggingface_hub import snapshot_download as get; get('intfloat/multilingual-e5-base', ignore_patterns=['onnx/*','openvino/*','*.bin']); get('oddadmix/whisper-large-v3-turbo-arabic-dialectal-v2', ignore_patterns=['onnx/*','openvino/*','*.bin'])"
$env:HF_HUB_OFFLINE = "1"
```

Transfer the classifier and private adapter via the team’s approved secure channel and verify their provenance before loading. Use the team’s existing private backend file. The following creates a template only if missing. In a fresh shell set `$p` to the chosen interpreter above. Leave the review switch and request limit at zero for unpaid checks. Existing process variables override the file.

```powershell
$runtime = "$env:LOCALAPPDATA/Fahmak/runtime"
New-Item -ItemType Directory -Force $runtime | Out-Null
$config = "$runtime/backend.env"
if (!(Test-Path $config)) { Copy-Item backend/.env.example $config }
$env:FAHMAK_SCRIPTED_DEMO = "0"
$env:FAHMAK_LOW_MEMORY = "0"
$env:FAHMAK_PRELOAD_SPEECH = "1"
$env:HF_HUB_OFFLINE = "1"
& $p -m uvicorn backend.main:app --env-file $config --host 127.0.0.1 --port 8001 --workers 1 --no-access-log
```

Use one worker. Check `Invoke-RestMethod http://127.0.0.1:8001/health` for classifier mode, adapter presence, cached models, loaded speech and the expected speech device. Keep low-memory mode off for previews on either device. Low-memory mode unloads models between requests and disables previews. CPU recognition can lag behind speech.

For approved paid use preserve the team's backend-only Azure endpoint, key, prompt and deployment settings. Follow the [backend review instructions](../backend/README.md) for `FAHMAK_LLM_REVIEW`, a separate `FAHMAK_REVIEW_TOKEN` and the authorized remaining `FAHMAK_AZURE_REQUEST_LIMIT`. A restart resets in-memory drafts and counters. Check the remaining allowance before restarting. Never place credentials in Vite. Generated options require independent human approval.

### Nabra and frontend

Complete the [Nabra installation](../ai/src/tts/README.md#set-up-on-windows) once, including the pinned CPU environment, checkpoint and CAMeL data. Then start this service in a second window.

```powershell
$env:CAMELTOOLS_DATA = Join-Path (Get-Location) 'ai/.cache/nabra/camel'
& ai/.venv-nabra/Scripts/python.exe -m ai.src.tts.server --port 8765 --threads 4
```

In a third window verify the voice is ready, then start Vite.

```powershell
Invoke-RestMethod http://127.0.0.1:8765/health
$env:VITE_TTS_BASE_URL = "http://127.0.0.1:8765"
$env:VITE_API_BASE_URL = "http://127.0.0.1:8001/api/v1"
npm.cmd ci --prefix frontend
npm.cmd run dev --prefix frontend -- --host 127.0.0.1 --port 5173 --strictPort
```

The [241 bundled clips](public/audio/shams) include the welcome narration and work without the sidecar. See the [notice](public/audio/NOTICE.txt). New text uses local Nabra and diacritization. Prepared display and speech copies leave the confirmed question and authorized answer labels intact.

### Voice and release checks

The AudioWorklet streams mono PCM to the recording dialog. Activity gates preview requests. The final pass checks the full recording. Explicitly finishing with the visible text confirms it only on an exact unchanged match with no suggested correction. Changed, uncertain, uploaded or automatically stopped recordings require inline review. Each receipt rotates the draft ID. Pending reviews keep polling. An answer eligibility refusal after confirmation leaves the question visible with Home and another-question actions. Only authorized answers reach the patient cards.

Run tests in a separate shell with the backend interpreter selected as above, the default test environment and Vite running. The browser suite uses isolated Chrome profiles.

```powershell
& $p -m pytest ai/tests -q
& $p -m unittest ai.src.tts.test_tts
npm.cmd run lint --prefix frontend
npm.cmd run build --prefix frontend
npm.cmd install --prefix .venvs/browser --no-save --ignore-scripts playwright-core@1.66.1
$env:NODE_PATH = (Resolve-Path .venvs/browser/node_modules).Path
node --test frontend/tests/*.js frontend/tests/questionFlow.browser.cjs
```

For the optional two-pass live test use a local synthetic Arabic WAV with a short question followed by silence, for example «بدك تروح على الحمام؟». Keep dynamic generation disabled. Set `FAHMAK_VOICE_WAV` to its absolute path and `FAHMAK_VOICE_REASON` to the expected refusal reason, such as `generation_disabled`. Run `node --test --test-name-pattern="confirmed microphone" frontend/tests/questionFlow.browser.cjs`. Chrome replays the file through the recording dialog. The live test expects identical visible and final transcripts on both attempts. Check physical microphone input, single-switch selection, spoken scanning and confirmation on the target device as well.

### Handover evidence and limits

- The reference machine has an i7-13650HX, 16 GB RAM and RTX 4050 Laptop GPU with 6 GB VRAM. This is a measured configuration, not a minimum requirement. A 6.975-second synthetic clip took 8.74–12.88 seconds through the CPU API and 0.80 seconds through the warm GPU API. Observed GPU usage was about 1.9 GB. CUDA loading took 14.67 seconds separately. Chrome replay showed first text in 1.83–2.34 seconds and cards in 0.87–0.88 seconds after finishing a recognized water question. These samples do not guarantee accuracy or latency.
- The physical microphone check returned near-silence. Verify a real speaker on each target machine. Chrome tests replay synthetic Arabic WAVs through microphone capture. Short phrases and dialect spelling can be misrecognized. Check the visible words, including negation, before confirming. Automatic stop, changed text and uncertain recognition require explicit review.
- Release checks used the actual classifier, E5, adapter and disabled dynamic generation. Pending approval, budget exhaustion and generated answer authorization used controlled responses. Live Azure and independent staff sign-off were unavailable on this machine. An authorized deployment needs backend-only `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`, `FAHMAK_LLM_REVIEW=1`, an independent ASCII `FAHMAK_REVIEW_TOKEN` of at least 32 characters, and a positive approved remaining request limit. Keep the team's configured prompt and supported deployment. Verify review capacity and remaining requests on health before any authorized paid test.
- The base is the tree shared by `origin/integration/final-mvp` and `origin/main` at audit time. Potential backend conflicts involve FastAPI lifespan registration, health inventory and the shared WAV upload handler in `backend/main.py`. Preserve other startup handlers and the session-bound final transcript route. Preview must never issue a review cookie or draft ID. The release leaves routing, GPT generation, semantic validation, review and budget code unchanged. Experimental contextual correction stays on its separate branch.
