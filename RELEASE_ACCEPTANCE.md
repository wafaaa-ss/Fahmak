# Fahmak — Phase 9 acceptance

## Final integration update — hold merge

Local supervised synthetic demonstration only. Await team acceptance, live speaker verification and an authorized human decision on real generated content. No clinical validation. See [startup and review instructions](README.md).

- Final focused checks on the changes following `6f6dbe4` passed. 75 cases via `python -B -m pytest -q -p no:cacheprovider ai/tests/test_backend_phase8.py ai/tests/test_llm_semantic_validation.py --tb=short`, plus the frontend lint and build commands below. These overlap the older suites and should not be added to those totals.
- Real Chrome and local classifier returned two choices for «بدك مي؟». Manual-style browser selection populated the patient's message. The Shams clip for «بدي مي» entered playback and stopped. No human microphone result from this pass. Earlier real file transcription sometimes changed meaning.
- A single live GPT-4.1 mini V2 submission for «بدك مساعدة؟» reached pending review with zero visible options. Local process budget moved from 49 to 48 of the original 50. No automatic approval. Separate browser sessions with mock Azure transport previously exercised review approval, display and selection. Rejection, expiry and owner isolation covered offline. The reviewer link needs a separate browser profile. The active page checks about once per second during review.
- The verifier accepts bounded wording variants and requires classifier agreement. Predefined responses cover water, pain location, pain presence, sleep and temperature. Help, meals, comfort, position changes and dizziness reached the generation gate on this device. Fatigue and rest requests lack safe mappings. F-02 remains blocked. «عندك وجع؟» disagreed with FOOD_REQUEST. Generation is never a generic fallback for OTHER. Low-memory mode and the external model requirements remain unchanged.

## Earlier Phase 9 snapshot — superseded for release decisions

**CONDITIONAL GO** for a supervised, loopback-only hackathon demonstration with synthetic questions and text fallback. Obtain explicit team acceptance before merging. Do not release for real patients, unattended voice interpretation or public hosting. Live human microphone acceptance is still outstanding. If that is mandatory for the demo, hold the release.

Tested tree `51d1aaf1a4fc78d544d71e7b6cda39cf3f192bea` (baseline `96d0998`, main `ab687cd`). The table below describes that earlier run only.

## Historical Phase 9 accounting

| Applicable automated cases | Passed | Failed | Skipped | Blocked |
|---|---:|---:|---:|---:|
| Candidate pytest incl. 18 TTS logic/server cases |167|0|0|0|
| Published classifier and legacy routing suites against candidate source |56|0|0|0|
| Published speech logic, FFmpeg and real adapter load |17|0|0|0|
| Historical phase17d rollback |0|0|0|1|
| Total identified 241 |240|0|0|1|

Subtests, manual scenarios, Playwright checks, lint and builds are not added to these totals. No existing browser test suite was found. Historical annotation, research and training workflows were outside scope. Offline final-evaluation plumbing ran without inference. ESLint, production build, npm direct dependency listing and both Python pip checks passed.

- Medium, routing compatibility. Python 3.11's structural protocol check created a mock attribute dynamically and selected the wrong verifier in 12 legacy cases. Static lookup now requires a declared independent method. All 56 passed on rerun. No intent override, threshold change or disagreement bypass.
- Low, packaging. One dataset test failed because three ignored blank templates were missing. Restored only the headers from f741b18. Never populate tracked templates with personal data.
- Medium, zoom. Answer markers overflowed by 64 CSS pixels at 640px and 200% CSS zoom. Bounded the marker to the card. Retest measured 640px scroll width and visible solid keyboard focus. This is not a full accessibility audit.
- Environment. Two speech tests initially lacked imageio-ffmpeg and PEFT in the test environment. Reran all 17 in the pinned backend environment with local models.
- BLOCKED. `phase17d/test_phase17d.py::test_rollback` compares archived source/config/model bytes before checking predictions. The private `ai/phase17d/local/baseline.zip` is absent. The prior handoff recorded router byte drift. No restoration or successful rerun is claimed.

## Real-device observations

FastAPI, low-memory mode, one CPU worker, real E5, LinearSVC and independent scope rules. Azure disabled. React in Chrome with the actual API returned two single-choice water labels and four multi-choice pain labels. No preselection. Cancellation cleared selection and explicit patient confirmation reached the receipt. Clarification retained context. RTL, 390px mobile, desktop, keyboard focus, high contrast and Space selection in single-switch scanning worked in the exercised paths.

| Input | Observed result |
|---|---|
| بدك تشرب مي؟ / وين بتحس بوجع؟ | WATER_REQUEST / PAIN_LOCATION agreed; library responses |
| بدك مي باردة ولا عادية؟ | F-02 open. TEMPERATURE_FEELING conflicts with WATER_REQUEST. Clarification, no generation |
| بدك مي عادية ولا فاترة؟ | WATER_REQUEST agreed. Eligible in principle. Prior live run reached pending review; no new paid call |
| وين بتحس بالوجع؟ / بدك تشرب مية؟ | Previously abstained. Both forms now returned library choices in the follow-up |
| حاسس بالبرد؟ / شو بدك؟ / بدك أفتح التلفزيون؟ | TEMPERATURE_FEELING / GENERAL_NEEDS / OTHER; clarification |
| بدك إياها؟ / شو الدوا المناسب؟ | UNDERSTANDING / WATER_REQUEST guesses blocked by scope. No medical advice |
| بدك تشرب مي؟ وين بتحس بوجع؟ | Compound stopped before classifier |

Real Whisper and LoRA on synthetic Shams audio: «ما عندي وجع» became «ما عندي وجه.» Negation remained but the meaning changed. «عندي صعوبة بالتنفس» and «بدي أحكي مع الممرض» retained core wording, with punctuation differences. File upload, browser WAV conversion, reject then correct, unchanged confirmation, renewed ID and revision to pain options worked. Session isolation, expiry, consumed IDs and changed text were covered offline. The prior physical microphone run picked up speaker audio inaccurately. No new human speech or live re-recording was confirmed. Require read-back and correction, especially for symptoms and negation. Never treat the absence of a correction warning as confidence.

**Mock only in Phase 9:** project GPT service with offline transport and review tests covered exact draft association, invalid schema/JSON, duplicate options, trusted expectations, approval checks, rejection, timeout/expiry and owner isolation. A separate browser fixture displayed the waiting screen then an approved synthetic pair without preselection. No real draft was approved. Grammar, roles, missing alternatives and patient perspective still need an authorized reviewer. Do not infer semantic reliability from JSON or the prior HTTP 200.

241 Shams MP3 files including welcome matched the manifest, filename hashes and teammate branch. Chrome decoded all 241. «بدي مي» played at 0.7 speed and stopped. Unlisted text remained unchanged with an Arabic notice. Optional dynamic Nabra and CAMeL data absent, no dynamic synthesis acceptance. Bundled speech is sufficient only for the stated limited demo.

## Timings and memory

Windows CPU observations, not benchmarks. Backend import to app construction 3.45s (excludes full socket readiness). Isolated Whisper service first synthetic clip 33.22s, resident subsequent clips 14.60s and 14.98s. Low-memory browser uploads to transcript 25.01s and 27.57s; cancellation control available. Standalone classification after speech libraries loaded 6.47s first, ~40–53ms warm. Browser submit to API reply 18.64s first, 107/110ms warm. Backend peak working set 5.30GB, then ~2.00GB. Health showed Whisper resident with E5/classifier absent during speech, then the reverse after classification. No observed crash across these requests. Keep optional TTS off and a single worker; no concurrency or long-duration capacity guarantee.

## Security, source and release

Reviewed main-to-candidate history, paths and dependency/asset changes. Pattern scan and exact local credential comparison found no embedded keys or reviewer token. No tracked runtime env, private recordings identified, model weights, caches, node_modules or dist. Public audio is the attributed Shams collection. No patient data identified; the inherited workbook was unchanged. This is not an exhaustive privacy or dependency vulnerability certification. Keep runtime secrets outside Git, never log patient text, use separate browser profiles and loopback only. In-memory shared-token review is not production authentication.

Open PRs at inspection: #3, #5, #7 and #8 are in the lineage. #4/#6 classification was selected without historical training artifacts. #9 UI and voice were reconciled with the real backend. #2 Granite and the contextual ASR experiment are outside runtime scope. Speech implementation matches 3e8a634. Preserve attribution in [frontend notes](frontend/README.md), [classification handoff](ai/FINAL_CLASSIFICATION_HANDOFF.md), [speech guide](ai/docs/WHISPER_INTEGRATION.md) and [audio notice](frontend/public/audio/NOTICE.txt). Nabra/Kokoro Apache-2.0 notice retained. Review third-party model, voice, font and language-data redistribution rights before external publication.

## Reproduction

Use [README](README.md) from the checkout root. Install the backend dependencies and team adapter outside Git. Use the separate test Python with pytest, openpyxl, nbformat and the backend API dependencies. Two environments are required by these Windows commands. Set the paths for your device. Fetch the two referenced source commits first.

```powershell
$base = "$env:LOCALAPPDATA\Fahmak"
$py = "$base\venvs\ai\Scripts\python.exe"
$be = "$base\venvs\backend\Scripts\python.exe"
$env:FAHMAK_LLM_REVIEW="0"
$env:FAHMAK_SCRIPTED_DEMO="0"
$env:AZURE_OPENAI_ENDPOINT=""
$env:AZURE_OPENAI_API_KEY=""
$env:HF_HUB_OFFLINE="1"
$env:TRANSFORMERS_OFFLINE="1"
$env:FAHMAK_LOW_MEMORY="1"
$env:FAHMAK_PROMPT="V2"
& $py -B -m pytest -q -p no:cacheprovider ai/tests ai/src/tts/test_tts.py --tb=short -ra
& $py -B -m pip check
& $be -B -m pip check
npm.cmd run lint --prefix frontend
npm.cmd run build --prefix frontend
npm.cmd ls --prefix frontend --depth=0
```

The following isolated runner reproduces the two external suites with unchanged tests, the current code and the trusted local adapter. It expects FAHMAK_WHISPER_ADAPTER in the external runtime file. Adjust the backend executable path if needed.

```powershell
@'
import tempfile, subprocess, pathlib, shutil, os,sys
from pathlib import Path
with tempfile.TemporaryDirectory() as td:
 t=Path(td)
 shutil.copytree('ai/src',t/'src',ignore=shutil.ignore_patterns('__pycache__'))
 shutil.copytree('ai/config',t/'config')
 for rev,f in [('3e8a634','tests/test_whisper_speech_logic.py'),('f741b18','tests/test_classifier.py'),('f741b18','tests/test_intent_router.py'),('f741b18','data/evaluation/routing_development_v0.1.csv')]:
  path=t/f;path.parent.mkdir(exist_ok=True,parents=True);path.write_bytes(subprocess.check_output(['git','show',rev+':ai/'+f]))
 env=dict(os.environ,PYTHONPATH=td)
 ret=subprocess.call([sys.executable,'-B','-m','pytest','-q','--tb=short','-p','no:cacheprovider','tests/test_classifier.py','tests/test_intent_router.py'],env=env,cwd=t)
 from dotenv import dotenv_values
 adapter=Path(dotenv_values(Path(os.environ['LOCALAPPDATA'])/'Fahmak/runtime/backend.env')['FAHMAK_WHISPER_ADAPTER'])
 dest=t/'models/fahmak_v1/adapter';dest.mkdir(parents=True)
 for name in ('adapter_config.json','adapter_model.safetensors','processor_config.json','tokenizer.json','tokenizer_config.json'):shutil.copyfile(adapter/name,dest/name)
 env.update(FAHMAK_VERIFY_MODEL='1',HF_HUB_DISABLE_PROGRESS_BARS='1')
 sys.exit(subprocess.call([str(Path(os.environ['LOCALAPPDATA'])/'Fahmak/venvs/backend/Scripts/python.exe'),'-B','-m','unittest','discover','-s','tests','-p','test_whisper_speech_logic.py'],env=env,cwd=t) or ret)
'@ | & $py -B -X utf8 -
```

## Proposed PR to main

**Title** — Fahmak supervised hackathon MVP with confirmed speech, guarded routing and accessible patient choice

**Body** — Integrates team speech, classification, Arabic UI, local audio, gated GPT V2 and human option review. Includes the Python 3.11 verifier dispatch, header-only templates and zoom fixes. Review the acceptance table and acknowledge ASR errors, blocked F-02, optional TTS, missing rollback archive and pending human microphone check. Keep paid generation disabled by default. Do not merge parallel historical branches over this integration. For rollback, stop the local services and redeploy the previously reviewed revision with its matching external artifacts.
