# Fahmak local Arabic speech

Shams uses the approved **Nabra-82M-v0.1** checkpoint and its female **`af_msa`** voice for both prerecorded and dynamic speech. This CPU sidecar is independent of Fahmak's Whisper environment and application backend. Setup downloads public dependencies and models. Synthesis runs locally and needs no account, API key, or accelerator.

## Resource boundaries

The API and Vite never start this process. Keep it off on a memory-constrained demo device until there is headroom alongside the main application. 82 million FP32 parameters alone would occupy about 313 MiB. This estimate excludes PyTorch, CAMeL, voice data, activations and synthesis buffers. Peak RAM has not been measured. Fewer CPU threads do not enforce a memory cap. The API's low-memory lock does not manage this separate process.

The bundled notice and Apache-2.0 license cover the reported Nabra/Kokoro attribution. Check separate distribution terms for third-party dependencies, voices and language data before redistribution. Setup below is optional and downloads external files. The pinned environment has not been installed or verified in the integration worktree.

## Set up on Windows

Use PowerShell from the Fahmak repository root with Git, Node and [uv](https://docs.astral.sh/uv/getting-started/installation/) on PATH. These versions were exercised with 64-bit Python 3.12 on Windows. The `espeakng-loader` wheel supplies the Windows eSpeak NG library and Arabic language data. The pinned Transformers version satisfies CAMeL Tools' dependency range.

```powershell
uv venv --python 3.12 ai/.venv-nabra
$ttsPython = 'ai/.venv-nabra/Scripts/python.exe'
uv pip install --python $ttsPython 'torch==2.16.0+cpu' --index https://download.pytorch.org/whl/cpu
uv pip install --python $ttsPython -r ai/requirements-tts.txt
uv pip check --python $ttsPython

& $ttsPython -m ai.src.tts.download
$env:CAMELTOOLS_DATA = Join-Path (Get-Location) 'ai/.cache/nabra/camel'
New-Item -ItemType Directory -Force $env:CAMELTOOLS_DATA | Out-Null
& ai/.venv-nabra/Scripts/camel_data.exe -i disambig-mle-calima-msa-r13
```

The downloader pins the Hugging Face revision and fetches only the configuration, weights, and `af_msa` voice. The environment, model bundle and CAMeL model data stay in ignored directories. The eSpeak phonemizer supplies phonemes only. The final waveform comes from Nabra.

## Start the sidecar and frontend

Run the sidecar from the repository root. It loads Nabra and the diacritizer before reporting readiness. Use the same port in the frontend setting if you change it.

```powershell
& ai/.venv-nabra/Scripts/python.exe -m ai.src.tts.server --port 8765 --threads 4
```

In another PowerShell terminal, start the frontend.

```powershell
cd frontend
$env:VITE_TTS_BASE_URL = 'http://127.0.0.1:8765'
npm.cmd ci
npm.cmd run dev
```

The integrated frontend defaults to bundled clips only. To enable the separately started service, set `VITE_TTS_BASE_URL` in `frontend/.env.local` and restart Vite. The browser rejects non-loopback TTS URLs. The sidecar binds to IPv4 loopback and accepts browser requests from local frontend origins. It accepts `POST /synthesize` with JSON `{"text":"بِدِّي مَيّ"}` and returns mono 24 kHz, 16-bit PCM WAV. `GET /health` reports readiness. Original text is limited to 600 characters. A prepared speech copy may include up to 1,800 characters to accommodate added marks. The sidecar neither logs submitted text nor saves dynamic audio. The browser keeps up to 16 generated clips in memory for up to 90 seconds and clears the cache on navigation.

## Static audio and pronunciation

The 241 distinct MP3s (240 for 241 text keys plus one welcome narration) are in [frontend/public/audio/shams](../../../frontend/public/audio/shams). The [manifest](../../../frontend/src/data/shamsAudio.json) records the model, revision, voice, filename, and pronunciation signature per phrase. The [catalog](catalog.mjs) draws from the shared welcome text, assessment, needs, pain and demo data, plus fixed guidance, scanner and confirmation phrases.

The frontend plays a bundled clip whenever its text matches the manifest. Bundled clips work while the frontend is served locally with the sidecar stopped and no Internet connection. New questions, unlisted answer labels, new combinations and their history entries use the local WAV endpoint when played. With the sidecar stopped, the frontend displays an Arabic audio error for unbundled text while keeping the text visible.

To update the catalog after changing copy, run the generator from the repository root. Matching phoneme sequences reuse the previous file. New clips use filenames based on their rendered bytes, so stale browser caches cannot supply revised audio. The generator retires files from the old manifest that the new manifest no longer references. Use `--force` to apply a new render profile to the whole catalog.

```powershell
& ai/.venv-nabra/Scripts/python.exe -m ai.src.tts.generate_assets
```

The [Palestinian dictionary](palestinian.json) defines word rules, exact phrase rules, and a few speech-only endings. The local processor preserves existing marks and quantities in the display. The one spelling exception restores the hamza in the complete food choice `بدك مي ولا اكل؟`. Speech can omit reviewed case endings at pauses. It leaves unmarked words unchanged when CAMeL's top MSA analyses disagree.

`POST /prepare` accepts `{"texts":["بدك مي؟"]}` and returns `originalText`, `displayText`, and `speechText` for each valid entry, with up to 32 entries per request. It prepares text only. Fahmak requests presentation text after submission or when rendering messages and history. AI inputs, editable text, option IDs and stored answers keep their original content. If the sidecar is unavailable, the frontend displays the original.

Nabra was trained on Modern Standard Arabic. Palestinian pronunciation can still sound MSA-influenced. Unmarked words with multiple readings and mixed Arabic/Latin text can be mispronounced. During phoneme checks, eSpeak treated words such as `وِين` and Palestinian qāf differently from some local speakers. Have a Palestinian Arabic speaker review ambiguous or clinically significant phrases. Browser autoplay policies may block the initial welcome narration. The visible replay button remains available.

Only Shams's initial welcome may autoplay. The rest of the application uses explicit speaker controls. The media player applies the accessibility speed setting, cancels playback and queued fetches when navigating or starting a recording, and drives the welcome's text reveal from the clip's playback position.

## Check the integration

```powershell
& ai/.venv-nabra/Scripts/python.exe -m unittest ai.src.tts.test_tts
Invoke-RestMethod http://127.0.0.1:8765/health
npm.cmd run lint --prefix frontend
npm.cmd run build --prefix frontend
```

The 74 synthetic QA cases cover vowel conflicts, unseen questions, negation, names, choices, pain scores and formal versus connected speech. Record the baseline before editing the pipeline. The current baseline is archived under `ai/.cache/nabra/review-v2/`. Running the before step again replaces it. Review candidate audio before publication.

```powershell
# Before changes only
& ai/.venv-nabra/Scripts/python.exe -m ai.src.tts.evaluate_pronunciation before
# After changes
& ai/.venv-nabra/Scripts/python.exe -m ai.src.tts.generate_assets --stage-only
& ai/.venv-nabra/Scripts/python.exe -m ai.src.tts.evaluate_pronunciation after
& ai/.venv-nabra/Scripts/python.exe -m ai.src.tts.listening_review
```

Open `listen.html` in that directory for local playback. The TSV contains original, display and speech text, phonemes, timings and listening limitations. The after step reuses identical phoneme sequences for this voice and render profile. Use a fresh evaluation directory if changing the acoustic model or rendering profile.

The [shared prompts](../../../frontend/src/data/guidance.js) drive both the UI and offline catalog. Reviewed static copy skips automatic morphological analysis. Dynamic input uses reviewed phrases and expressions, dictionary readings, then conservative local CAMeL suggestions for uncovered words. Speech-only rules distinguish a stop from a following word. eSpeak receives punctuation and selected connected and pausal readings. The installed KPipeline.infer accepts a phoneme string and speed with the voice pack. There is no separate SSML or emotion layer.

Synthesis runs at 1.00. The normal player rate stays 0.90 with pitch preservation. Slower and faster synthesis samples are available for listening. Technical checks cannot certify dialect authenticity. A Palestinian speaker should assess intelligibility, especially names, ambiguous vocabulary, emphatics, diphthongs and qāf.

## Attribution

Nabra-82M-v0.1 and the Kokoro fork are distributed under Apache-2.0. The official model card credits Oddadmix, hexgrad's Kokoro-82M, StyleTTS2, and the Kikiri TTS training recipe. This integration uses the pretrained artifacts without training or fine-tuning. [Nabra model card](https://huggingface.co/oddadmix/Nabra-82M-v0.1) · [Oddadmix Kokoro implementation](https://github.com/Oddadmix/kokoro) · [Kokoro license](LICENSE-KOKORO.txt) · [CAMeL Tools](https://github.com/CAMeL-Lab/camel_tools)
