# Fahmak AI

**Team handoff:** start with [docs/HANDOFF.md](docs/HANDOFF.md) for completed
work, local setup and the next owner's ordered tasks. Collect independent human
questions before viewing synthetic examples.

**Speech AI:** See the [Fahmak V1 speech guide](docs/WHISPER_INTEGRATION.md)
for Palestinian Arabic transcription, pilot results, setup and backend confirmation.

## Phase 1 pilot dataset and review workflow

Phase 1 now adds 400 synthetic Arabic questions (20 intents; 80% PS / 20% MSA),
100 separate challenge questions, empty human/expert collection templates, a
10-sheet review workbook and validated review import. No model training or
train/validation/test split has taken place. All generated examples remain pending.
The Phase 0-only description below is retained as environment setup history.

Read `docs/human_collection_instructions.md` and `docs/intent_definitions_blind.md`
**before** viewing synthetic examples if collecting independent human questions.
Then use `docs/annotation_guidelines.md`, `docs/dataset_card_v0.1.md` and
`config/intents.json` for review. `docs/phase1_report.md` records measured results.

With the external venv's Python, run from the repository root:

```powershell
$aiPython = "$env:LOCALAPPDATA\Fahmak\venvs\ai\Scripts\python.exe"
& $aiPython ai/scripts/create_phase1.py  # Recreate missing header-only raw templates safely after cloning.
& $aiPython ai/scripts/validate_dataset.py
& $aiPython -m pytest ai/tests/test_phase1.py -q
& $aiPython ai/scripts/import_reviews.py --workbook ai/data/Fahmak_Dataset_Review.xlsx --dry-run
# After human reviews are complete, export a new version (never overwrites inputs):
& $aiPython ai/scripts/import_reviews.py --workbook <completed-copy.xlsx>
```

The importer reads both authoritative review worksheets, not edits to the reference
sheet. Only review flags, reviewer ID, status and notes may change on synthetic
rows. Suggested text/label changes belong in notes with needs_revision.
Each export creates a unique directory in `data/processed` with synthetic reviews,
collected human/expert rows, approved, rejected, needs_revision and a hash manifest.
Pending is never exported as approved. It does not append to raw CSVs.

`create_phase1.py` materializes the explicitly authored text in config files and
refuses to replace differing generated CSVs or intent definitions. Existing raw
files are preserved. `build_review_workbook.py --output <new-path.xlsx>` creates a
new workbook and refuses replacement. It does not preserve prior human reviews
into a fresh workbook: always keep and import the reviewed copy.
Raw collection files stay ignored by Git. Synthetic pilot, challenge and initial
review workbook have explicit ignore exceptions; inspect workbook content before
any future commit, since it may later contain human inputs.

Optional `scripts/verify_workbook_excel.ps1` requires desktop Excel and a pristine
pilot workbook. It tests formulas with temporary edits, restores them, saves native
formula caches and exports internal previews outside the repository. It refuses
a workbook whose initial statistics indicate existing reviews or collection.
The delivered workbook has been recalculated in Excel; openpyxl alone cannot
recalculate Excel formulas. The corresponding pytest cache test checks that
delivered artifact, not a newly generated unrecalculated copy.

Arabic healthcare communication support, with a focus on Palestinian Arabic.
Phase 0 originally provided environment setup and notebook placeholders. Phase 1
adds the explicitly synthetic pilot described above. There is no trained Fahmak
classifier, downloaded model, API implementation, or measured product performance yet.

## Planned architecture

Whisper Small speech recognition → Arabic preprocessing →
`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` sentence embeddings
→ Logistic Regression / Linear SVM intent classification → optional structured LLM
integration → text-to-speech. A future FastAPI layer will connect AI components
to the application. Local development uses CPU; primary training uses Google Colab.

## Directories

- `data/raw`: immutable source data; `processed`: derived data; `external`: external sources.
- `data/synthetic`: explicitly labeled synthetic examples; `evaluation`: held-out data;
  `audio`: approved recordings. These locations are ignored by default.
- `data/approved`: explicitly reviewed, non-sensitive data eligible for Git tracking.
- `notebooks`: six ordered exploration, preprocessing, embedding, training,
  evaluation, and comparison notebooks, currently Markdown placeholders.
- `models/intent_classifier`, `models/embeddings`: generated artifacts, ignored by Git.
- `src`: preprocessing, classification, embeddings, speech, LLM, and path utilities.
- `config`, `scripts`, `tests`, `reports/figures`, `reports/metrics`, `docs`:
  configuration, tooling, future tests, outputs, and documentation.

## Windows installation

Install official 64-bit Python 3.11 per user. In PowerShell at the repository root:

```powershell
$basePython = "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe"
& $basePython -m venv "$env:LOCALAPPDATA\Fahmak\venvs\ai"
$aiPython = "$env:LOCALAPPDATA\Fahmak\venvs\ai\Scripts\python.exe"
& $aiPython -m pip install --upgrade pip setuptools wheel
& $aiPython -m pip install torch --index-url https://download.pytorch.org/whl/cpu
& $aiPython -m pip install -r ai/requirements.txt
& $aiPython -m ipykernel install --user --name fahmak-ai --display-name 'Fahmak AI (Python 3.11)'
& $aiPython ai/scripts/check_environment.py
& $aiPython -m pip check
& $aiPython -m jupyterlab
```

Install CPU torch first: the requirements file alone does not select a CPU wheel.
`requirements-lock.txt`, when present, records the verified Windows environment;
recreate with the CPU index first, then install that lock file from PyPI.
The virtual environment lives outside OneDrive. Optional activation:
`. ./ai/scripts/activate.ps1`. If execution policy blocks activation, use the
explicit Python executable; no system policy change is necessary.
In VS Code use **Python: Select Interpreter → Enter interpreter path** and select
that executable. For notebooks select **Fahmak AI (Python 3.11)**.

## Configurable paths and secrets

`src/utils/paths.py` uses `pathlib`, resolves defaults relative to `ai/`, and
supports `FAHMAK_DATA_DIR` and `FAHMAK_MODELS_DIR`. Set these environment variables
before importing it. `.env.example` contains empty credentials only. A local
`.env` is ignored; scripts do not automatically load it. Use `python-dotenv`
explicitly in future entry points when needed. Never commit tokens or patient data.

## Google Colab

Clone the authorized repository into the runtime (authenticate privately if needed),
then install `ai/requirements-colab.txt`. This file intentionally omits torch and
does not use the Windows lock file. It leaves selection of GPU torch to Colab;
pip may still need compatible dependencies, so review resolver output and run
`pip check` in the runtime. Restart the runtime after package changes when required.
The strict local checker expects Python 3.11, a venv, and CPU torch; those checks
are intended for Windows, not Colab's managed environment.

Example notebook setup after cloning and optional Google Drive mounting:

```python
import os
import sys
from pathlib import Path

repo = Path('/content/Fahmak')  # adjust to the actual clone location
ai_root = repo / 'ai'
os.environ['FAHMAK_DATA_DIR'] = '/content/drive/MyDrive/Fahmak/data'
os.environ['FAHMAK_MODELS_DIR'] = '/content/drive/MyDrive/Fahmak/models'
sys.path.insert(0, str(ai_root))
from src.utils.paths import DATA_DIR, MODELS_DIR
```

For local notebooks add the resolved `ai/` folder to `sys.path` and use defaults,
or set the same environment variables to approved storage. Read raw data from
`DATA_DIR / 'raw'`, write transformations to `processed`, and save future trained
artifacts under `MODELS_DIR / 'intent_classifier'`. Keep provenance, licenses,
split definitions, preprocessing settings, and model configurations alongside
artifacts. Drive paths above are examples, not prerequisites or existing data.

## Verification and collaboration

`check_environment.py` imports every requested dependency, checks Arabic UTF-8
CSV roundtripping and CPU tensors, then trains a temporary built-in Iris classifier,
saves/loads it, and verifies held-out predictions. Temporary files are removed.
`reports/metrics/environment.json` records actual results; Iris accuracy is solely
an environment smoke test, never Fahmak performance. No model download occurs.

Work on `feature/ai-development`; preserve frontend/backend ownership. Review
`git diff` and ignored files before commits. Use `data/approved` only after explicit
non-sensitive data review; other data folders remain ignored by default. Do not
force-add private data. No commits or pushes are required by Phase 0.

The planned ML pipeline is provenance review → leakage-safe split → EDA → Arabic
normalization → baseline features / MiniLM embeddings → Logistic Regression and
SVM comparison → held-out macro-F1, per-intent metrics, confusion matrices and
error review. Synthetic and human data must be labeled separately. See
`docs/development_plan.md` for subsequent phases.
