# Fahmak functional polish handoff

Source: `integration/final-frontend-live` at `aa1086e1e576b10597f97d6c4df4f2ae90e65060`. Isolated branch: `fix/final-functional-polish`. No deployment, hosting, workflow, environment, model, prompt, artwork or audio asset files modified. No automatic deployment or merge.

## Changes

- Retain the complete authorized answer selection within the active session. Review, undo, cancel, history and independent fallback actions preserve the patient's control. Scanning continues after each toggle. Two distinct presses 140 ms to the configured 350/550/850 ms apart review the **existing** selection. A separate action confirms the message. Explicit review remains available.
- Map conservative Arabic variants to existing pictures and icons. Unrecognized labels retain neutral markers. Keep text and the retry control when audio fails. Try the configured Nabra service after a prerecorded clip fails its retry. No browser voices.
- Compare the last visible Whisper preview with the proposed final transcript, emphasize changed spans and retain inline editing. No changes to inference, VAD, overlap, CPU/CUDA selection or draft expiry. Separate unavailable options, budget, rate limit, review outcomes and genuine clarification.
- Extend closed grammar for pain, heat/cold alternatives, open needs and bathroom assistance. Open needs require multiple-choice GPT drafts and human review. Classification, verification and GPT-02 still apply.

## Verification

- Real E5/classifier and FastAPI with production React in Chrome, paid generation disabled in an isolated process. Selected head and abdomen, deselected back, verified both remaining labels through review, confirmation and history in normal and switch modes. Cold/heat returned both alternatives. Help, bathroom, bathroom assistance, raising the bed and open needs reached the generation gate. Shams playback started and ended. Unavailable synthesis kept the exact text with a retry notice.
- 86 focused Python checks passed: `python -B -m pytest -q -p no:cacheprovider ai/tests/test_backend_phase8.py ai/tests/test_llm_semantic_validation.py`. Includes offline transport, review, transcript confirmation/correction and preview checks.
- From frontend: `node --test tests/*.test.js` passed 10. `node --test tests/questionFlow.browser.cjs` passed 15 mocked browser scenarios plus their parent suite. Chrome and playwright-core on NODE_PATH required for browser tests only. Optional test-only FAHMAK_TEST_ASK points to the isolated build's question page. ESLint, production build without running AI dependencies and git diff --check passed.
- No live Azure inference or approval performed. Existing demo allowance unchanged at 48 when checked. Physical live voice, GPU timing, Nabra synthesis and hosted integration remain unverified. Check live speech and corrected/unchanged text on target hardware, then have an authorized reviewer inspect a real draft before allowing display. No clinical validation.
- «تعبان» predicted temperature and «بدك ترتاح؟» predicted sleep. Both remain outside scope. «بدك مي ولا أكل؟» predicted food alone and requires clarification. Cold versus regular water still disagrees. No unsafe relabeling.

## Deployment integration

No API path, schema, cookie, CORS, authorization or runtime dependency changes. Production defaults to same-origin /api/v1 and /health. Existing VITE_API_BASE_URL accepts a trusted HTTPS backend including /api/v1. Forward /health at its origin. Existing optional VITE_TTS_BASE_URL accepts an approved HTTPS or same-origin TTS base. Keep all secrets server-side. Provide HTTPS microphone access and serve /voice-capture.js. Cross-origin access still needs compatible existing credential and origin policy. Prefer a same-origin proxy. A static frontend build does not host AI. Keep one stateful backend worker for sessions, review queue and allowance, without resetting the remaining budget.

In a separate clean integration checkout based on the source commit, fetch and inspect the single patch before applying it. Do not overwrite concurrent edits. If the deployment branch has conflicts, coordinate them with its owner before continuing.

```sh
git fetch origin fix/final-functional-polish
git diff --stat aa1086e1e576b10597f97d6c4df4f2ae90e65060 FETCH_HEAD
git cherry-pick -x FETCH_HEAD
npm run lint --prefix frontend
npm run build --prefix frontend
```

## Changed files
- FINAL_FIXES_HANDOFF.md
- ai/tests/test_backend_phase8.py
- backend/policy.py
- frontend/src/components/accessibility/Preferences.jsx
- frontend/src/components/accessibility/SingleSwitchScanner.jsx
- frontend/src/components/accessibility/useScan.js
- frontend/src/components/communication/VoiceRecorder.jsx
- frontend/src/data/communication.js
- frontend/src/pages/Answer.jsx
- frontend/src/pages/Ask.jsx
- frontend/src/pages/Confirmation.jsx
- frontend/src/services/communicationService.js
- frontend/src/services/questionService.js
- frontend/src/services/shamsAudio.js
- frontend/tests/questionFlow.browser.cjs
- frontend/tests/questionService.test.js
