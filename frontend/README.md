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


## Phase 8 integration

Based on ASR/backend `157de3664c02f380cda5fdd78466cbb9600b4533` and the team's frontend update from `f52bbad` to [d0c6aaf](https://github.com/wafaaa-ss/Fahmak/commit/d0c6aaf9dfaa792205d24169d750ec4ede04b3e2). The live path uses MediaRecorder, WAV conversion and FastAPI. The frontend does not generate answers or use browser recognition.

- After transcription, explicitly confirm the original or edited text, reject it, or request a correction via `POST /api/v1/transcripts/review`. Every receipt replaces the draft ID. Send exactly the reviewed text with its new ID, after a separate submit action. Editing invalidates the receipt. Use the original browser session throughout.
- F-04 keeps the first question, latest revision and raw recording transcript separately in memory. Clarification uses the renewed ID and requires another review. After staff rejection, edit as a new text question. A patient clarification cancels the prior answer session. No option is preselected or added by the UI. F-02 remains open. A routing disagreement still blocks generation.
- A-01 uses distinct numbered shapes without inferring meaning. A-02 adds explicit keyboard outlines. Check switch navigation and contrast on the target device before release.
- [Shams audio and optional Nabra setup](../ai/src/tts/README.md) use the [published notice](public/audio/NOTICE.txt). Static clips work without the local service. Leave VITE_TTS_BASE_URL blank unless you separately start the sidecar. Text remains visible when audio is unavailable. The TTS service receives no API cookies or review credentials. Presentation copies never replace editable questions or approved labels in the session.

### Windows integration worktree

Use the existing external runtime file and local classifier artifact. These commands intentionally disable paid generation for local checks. Use separate PowerShell windows.

```powershell
Set-Location "$env:LOCALAPPDATA\Fahmak\phase8-frontend"
$env:FAHMAK_SCRIPTED_DEMO = "0"
$env:FAHMAK_LOW_MEMORY = "1"
$env:FAHMAK_LLM_REVIEW = "0"
$env:HF_HUB_OFFLINE = "1"
& "$env:LOCALAPPDATA\Fahmak\venvs\backend\Scripts\python.exe" -m uvicorn backend.main:app --env-file "$env:LOCALAPPDATA\Fahmak\runtime\backend.env" --host 127.0.0.1 --port 8001 --workers 1
```

```powershell
Set-Location "$env:LOCALAPPDATA\Fahmak\final-mvp\frontend"

Remove-Item Env:VITE_TTS_BASE_URL -ErrorAction SilentlyContinue
npm.cmd run dev
```

## Vercel demo

Use the frontend directory as the Vite project root with npm ci, npm run build
and dist. Deploy deploy/vercel-demo. Production and preview builds always use
/api/v1 and /health on the page origin. VITE_API_BASE_URL can be unset.
Only npm run dev uses 127.0.0.1:8001 and supports optional loopback TTS.
Use 127.0.0.1:5173 for local cookie compatibility. Vite preview alone does
not implement the Vercel rewrites.

Keep one backend worker and the tunnel running. When the tunnel changes,
replace both destination hosts in vercel.json and deploy the new commit.
Verify /health and a synthetic question on the preview before promotion.
The external proxy times out after 120 seconds. Never retry paid requests
automatically. Use synthetic data and keep paid generation disabled.
The Quick Tunnel is public even if the preview is protected. For private
access, replace it with an authenticated origin and a server-side proxy
that supplies origin credentials only after user authentication.
