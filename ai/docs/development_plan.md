# Fahmak AI development plan

Only Phase 0 is authorized in the initial setup task. Later phases need their
own task scope. No production claims follow from environment smoke tests.

| Phase | Scope and exit evidence |
|---|---|
| 0: Environment Setup | Isolated Python 3.11 CPU environment, imports, Arabic CSV, classifier persistence smoke test, pip check and documented paths. |
| 1: Dataset Design and Collection | Define intents, consent/provenance and licenses; approved non-identifiable Arabic/Palestinian examples; label synthetic sources explicitly. |
| 2: Exploratory Data Analysis | Review class balance, dialect coverage, duplicates and source distribution. |
| 3: Data Cleaning and Preprocessing | Preserve raw data, version transforms, split by source/speaker where applicable, prevent train/evaluation leakage. |
| 4: Sentence Embeddings | Compare baseline representations with multilingual MiniLM; record model revision and settings. |
| 5: Intent Classification | Reproducible Logistic Regression and SVM experiments, train-only fitting and validation-based tuning. |
| 6: Model Evaluation and Comparison | Held-out macro-F1, per-class precision/recall, confusion matrix, robustness/error review; report actual measurements only. |
| 7: Speech Recognition | Evaluate Whisper on authorized audio, Arabic/dialect errors and CPU/Colab tradeoffs. |
| 8: LLM Integration | Define provider, secret handling, communication assistance boundaries, and evaluate generated responses. |
| 9: API Integration | Agree FastAPI contracts with backend team; integrate validated artifacts and planned TTS through interfaces. |
| 10: End-to-End Testing | Evaluate speech-to-intent-to-response, accessibility flows, latency, failure handling and privacy before demo. |

All phases must keep raw, processed and evaluation data separate, track provenance,
and distinguish implemented behavior from placeholders. Communication assistance
must not be presented as a validated diagnostic or treatment system.
