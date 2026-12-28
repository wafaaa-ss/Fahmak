# Experimental classification inference

Run from `ai` with a trusted model and compatible Python environment.

```python
from src.classification.classifier import classify_question

result = classify_question("وين الوجع؟")
print(result)
```

Illustrative output only (invented scores for this example)

```json
{
  "question": "وين الوجع؟",
  "intent": "PAIN_LOCATION",
  "margin": 0.25,
  "route": "classifier_candidate",
  "requires_confirmation": true,
  "reason": "threshold_met"
}
```

## Pipeline

Paths below are relative to `ai`. Settings come from
`config/intent_classifier_config.json`. The 20 labels are checked against
`config/intents.json` and the ordered classifier classes.

1. Apply NFC, remove U+064B–U+0652, U+0670 and tatweel, collapse whitespace and trim.
   Preserve punctuation, dialect and negation. The returned question keeps the original string.
2. Prefix the normalized text with `query: ` and encode with
   `intfloat/multilingual-e5-base` on CPU. E5 produces a normalized 768-dimensional vector.
3. Score with balanced LinearSVC (C = 1.0) from
   `models/intent_classifier/intent_classifier.joblib`. The model root follows
   `FAHMAK_MODELS_DIR` in `src/utils/paths.py`. Only use trusted joblib files.
   Both models load lazily and are cached per process. E5 may download weights on first use.
4. Subtract the second-highest decision score from the highest. This margin is
   uncalibrated and can exceed one. It does not give a probability.

## Routing

| Condition | Route | Reason |
| --- | --- | --- |
| Non-string or empty after normalization | clarification | invalid_input |
| Configuration, loading or inference failure | clarification | inference_unavailable |
| OTHER at any margin | clarification_or_llm | other_intent |
| Remaining margin below 0.09 | clarification_or_llm | low_margin |
| Remaining margin at least 0.09 | classifier_candidate | threshold_met |

Clarification returns null intent and margin. Non-string questions become an empty string.
Fallback retains a provisional label for inspection. Never trigger predefined options
from fallback. No LLM is called here. Every candidate requires patient or caregiver
confirmation. Even a large margin can miss compound, ambiguous or unknown questions.
This module generates no patient answers, diagnoses or treatment advice.

## Verified CPU environment and performance

Run PowerShell from `ai`. The separate Windows x64 inference environment uses
CPython 3.12.10. The shared development checker expects Python 3.11.
Use `requirements-classification-lock.txt` for this environment only. Its
52 entries include a hashed Windows CPython 3.12 CPU wheel. Keep the shared
requirements separate. The verified versions are scikit-learn 1.6.1,
sentence-transformers 5.7.0, transformers 5.24.1, torch 2.14.1+cpu,
joblib 1.6.0, NumPy 2.4.6, SciPy 1.17.1, huggingface-hub 1.31.0,
tokenizers 0.23.1 and safetensors 0.8.0. The shared lock differs in
scikit-learn, transformers and torch.

```powershell
$p = "$env:LOCALAPPDATA\Fahmak\venvs\intent-312\Scripts\python.exe"
& $p -m pip check
& $p -m pytest tests/test_phase1.py tests/test_classifier.py
# Use offline mode only after caching the weights.
$env:HF_HUB_OFFLINE = "1"
& $p -m scripts.evaluate_classification_challenge
```

The inference snapshot for `intfloat/multilingual-e5-base` resolved to
`d128750597153bb5987e10b1c3493a34e5a4502a`. The training revision is
undocumented. The package lock does not pin model weights. The loader uses
the model name, so verify the cached snapshot before comparing runs.

In Phase 16B a fresh process with cached weights took 3.830 s for the SVM
and 18.225 s for E5, including associated imports. First inference took
196.99 ms. After warm-up, 50 sequential CPU calls across five questions
averaged 51.41 ms with a 49.94 ms median and 63.57 ms P95. These local
measurements exclude downloads, speech recognition and backend overhead.

## Synthetic challenge diagnostics

The smoke question “عندك وجع ودوخة؟” produced FOOD_REQUEST at margin
0.3551 despite mentioning pain and dizziness. A large margin cannot establish
that one intent represents the whole question.

The evaluation script reads `data/evaluation/challenge_questions_v0.1.csv`
and writes `classification_challenge_results.csv` and
`classification_challenge_metrics.json` under `reports/metrics`.
All 100 synthetic annotations await review. Proposed LLM and clarification
routes are pooled for scoring. No selection between them was tested.

| Category | Correct routes | False accepts | Correct accepted single labels |
| --- | --- | --- | --- |
| Compound | 7/25 | 18 | N/A |
| Unsupported | 18/25 | 7 | 0/7 |
| Ambiguous | 7/20 | 13 | N/A |
| Negated | 15/15 | 0 | 15/15 |
| Simulated ASR | 0/15 | 15 | 14/15 |
| Total | 47/100 | 53 | 29/37 |

There were no false rejects. Eight accepted single labels were wrong at
margin >= 0.09. Two additional accepted compound predictions fell outside
both labels. Single-label scoring includes OTHER and intended ASR labels,
even when policy requests fallback. It excludes compound and unlabeled
ambiguous rows. Correct topic classification does not establish negation
understanding or a patient's response.

The split manifest matched 140 base and 345 expansion training IDs. No
normalized exact matches were found. The Phase 1 character 2–5 gram TF-IDF
screen (cosine >= 0.82) flagged F-CH-0098 “فهمت فهمت علي” against
FA-NEW-0374 “فهمت علي؟” at 0.8331. All rows were retained. Excluding this
possible overlap gives 47/99 correct routes and 28/36 correct accepted
single labels. Lexical screening can miss paraphrases. The ASR examples
are simulated and these results provide no independent clinical validation.


## Previously reported evaluation

Validation accuracy was 83.33%. Test accuracy was 80% and test macro F1 was
77.17%. At the notebook margin threshold, accepted test accuracy was 84%
with 83.33% coverage. These figures describe the experiment, not a guarantee
for new speakers or clinical settings. Runtime routing also diverts OTHER.

## Phase 17A safety routing

Applications should call the separate router before considering response options.
The Phase 16 classifier remains available for diagnostics. Never map its margin
or candidate directly to patient-facing choices.

```python
from src.classification.intent_router import route_question

typed = route_question("مش عطشان بعد ما رجعت من الساحة؟")
spoken = route_question("حاب تشرب من القنينة؟", source="asr", asr_certain=None)
```

Pass the original text, including negation. The default source is typed text.
Speech adapters must specify `source="asr"`. Only an explicit Boolean True
from a separate quality assessment allows ASR to proceed. Missing or uncertain
quality requests clarification. The router cannot detect unmarked transcripts.
It never infers transcription quality from SVM scores.

Every result includes `question`, `candidate_intent`, `margin`, `route`, `reason`,
`verification_status`, `requires_confirmation=True` and
`allow_response_options=False`. Candidate and margin are null on early exits
or inference failure. Treat the candidate as diagnostic even on disagreement.

| Route | Meaning and caller action |
| --- | --- |
| compound | Multiple questions or topics suspected. Ask one question at a time. |
| clarification | Invalid, uncertain, ambiguous, low-margin or failed assessment. Ask for clarification. |
| unsupported | OTHER candidate (unverified) or verifier deferral. Withhold predefined options. |
| human_confirmation | Verifier unavailable. Require explicit review of the full question and candidate or clarify. |
| confirmed_single | Verifier agreed on one supported intent. Patient or caregiver confirmation remains mandatory. |

The router implements no release action. A separate human workflow must record
confirmation against the original question before any options can be released.
Do not treat a verifier's agreement as patient consent.

### Verifier integration

Inject a trusted synchronous object via `route_question(text, verifier=adapter)`.
Implement `SemanticVerifier.verify(question, candidate_intent)`. Evaluate the whole
original text independently, including negation and any second request. Return
a `Verdict("single", intent)` for one supported intent or a label-free
`Verdict("compound")`, `Verdict("ambiguous")` or `Verdict("unsupported")`.
Every eligible candidate goes through this check, including high margins.
A different label cannot replace the candidate. Existing Phase 16 deferrals
cannot be upgraded. The adapter must enforce its own timeout and output parsing.

Statuses are `not_attempted` for early clarification or compound guards,
`unverified` for OTHER, `unavailable` for a missing adapter, `failed` for
exceptions or invalid replies, `disagreed` for conflicting labels, `deferred`
for non-single verdicts and `verified` for explicit agreement. No real semantic
verifier, LLM or speech recognizer is included.

### Development and validation

Run `python -m pytest tests` in the isolated environment from `ai`.
Keep `data/evaluation/routing_development_v0.1.csv` with the router tests.
It is ignored locally by the existing data rules. The 24 synthetic unreviewed
cases specify mock inputs, not real classifier predictions. A single mock
verdict agrees with the supplied label, an uppercase label challenges it,
none omits verification and error simulates a timeout.

No normalized exact matches were found against the 545 manifest rows and
100 challenge questions under either normalization. Maximum joint character
2–5 gram TF-IDF cosine similarity was 0.374 (screen 0.82). This cannot rule
out semantic overlap. The older challenge set remains exploratory.

With real CPU inference and no verifier, the 100 challenge texts yielded 61
human reviews, 21 clarifications, 11 unsupported and 7 compound routes.
No ASR quality metadata was supplied in this text-only run. These counts do
not measure semantic accuracy. For example “أجيبلك بطانية وأتصل بأخوك الكبير؟”
missed the compound guard and went to human review. Topic matching can also
over-defer related concepts. No conjunction alone establishes a compound.

Before deployment, independently review new held-out dialect and negation
cases, single-topic alternatives and compound requests. Validate actual ASR
quality signals and the future verifier separately. Measure false acceptance,
missed compounds, correct single-intent acceptance and review burden. Test the
downstream confirmation boundary, including timeouts and stale confirmations.
## Phase 17B • Team adapter contract

The repository's LLM package currently exposes no callable verifier. This is a
proposed integration boundary. No model or network client is included.

From the backend call `route_question(original_text, source=source,
asr_certain=quality, verifier=team_adapter)`. Resolve source and quality
server-side. Keep missing ASR quality unknown. Never accept a caller-provided
verdict, margin, route or release flag. Run the synchronous router off the
event loop and keep the classifier warm.

The team adapter implements `verify(question: str, candidate_intent: str) -> Verdict`.
Send only the original question and proposed label as data. Keep instructions
separate, treat question content as untrusted, preserve dialect and negation,
and evaluate the full meaning independently of the suggestion. Omit the
SVM score, patient identifiers, expected annotations and previous predictions.
Do not request treatment, diagnoses, generated answers or options.

Proposed wire request and two alternative valid replies

```json
{"question":"هل أملأ لك كأس الماء؟","candidate_intent":"WATER_REQUEST"}
```

```json
{"kind":"single","intent":"WATER_REQUEST"}
```

```json
{"kind":"ambiguous","intent":null}
```

Require exactly these two reply fields in a single JSON object. Reject duplicate
keys, extra prose, unknown fields and invalid types. For single require one
canonical supported name from config/intents.json excluding OTHER. Preserve
a different supported label so disagreement reaches the router. For compound,
ambiguous or unsupported require null. Map a validated reply to
`Verdict(kind, intent)`. Do not coerce invalid outputs into agreement. Bound
request size and duration in the adapter and raise on timeout or invalid reply.
Pass None when unavailable. Never substitute either evaluation mock in production.

### Backend confirmation boundary

1. Store the original question revision, session, route, proposed intent and
   verification status on the server with a fresh expiring request ID.
   Keep response options blocked for every route. Log outcome codes rather
   than patient text. Do not send sensitive content to an unapproved service.
2. For compound ask one question at a time. For clarification collect a revised
   question. For unsupported use a staff-assisted path. Re-route each new input.
3. For human_confirmation require an explicit review of the question and the
   proposed meaning. For confirmed_single semantic agreement still leaves
   patient or caregiver confirmation outstanding. Rejection, silence or
   uncertainty cannot count as confirmation.
4. Only a separate authenticated backend action may record explicit confirmation
   by the authorized patient or caregiver and permit the matching option set.
   Bind it to session, request ID, question revision and intent. Check ownership,
   expiry and unchanged state atomically. Reject replay and invalidate on edits,
   corrections, cancellation or session changes. Confirming an intent never
   selects an answer. This backend action has not been implemented here.

### Frozen evaluation protocol

From ai with the intent-312 interpreter and cached E5 weights

```powershell
$env:HF_HUB_OFFLINE = "1"
& $p -m scripts.evaluate_routing
& $p -m pytest -p no:cacheprovider tests
```

Use data/evaluation/routing_evaluation_v0.1.csv independently of development.
The 100 synthetic questions have pending review, one group per original
scenario and 16 or 17 examples per category. Keep the input frozen. Review
in outputs/phase17b/routing_review.xlsx at repository root and adjudicate
corrections into a new version. Check grouping, polarity, topic boundaries,
unsupported vs ambiguous, and recoverability of simulated transcripts.
The overlap audit uses two normalizations and joint character 2–5 gram TF-IDF
cosine >= 0.82 within the set and against existing question CSVs and Arabic
review workbook cells. This cannot rule out conceptual overlap.

The script overwrites only reports/metrics/routing_17b_results.csv and
routing_17b_metrics.json. It uses real classifier inference in all modes.
no_verifier passes no semantic adapter. mock_oracle reads expected annotations
only when consulted. mock_agree echoes every eligible suggestion. Both are
artificial controls. Neither estimates actual team LLM quality.

Exact routing accuracy uses the six categories' proposed final routes.
Human review is a deferral and never counts as confirmed_single. Acceptance
means the confirmed_single route, never option release. False acceptance uses
the 67 expected non-single routes. Single acceptance uses 33 clear or negated
items. Correct single acceptance also requires the right label. Compound
precision uses predicted compound rows and recall uses expected compounds.
Human review and clarification rates divide by all questions. Null denotes
an empty denominator. Raw intent accuracy independently runs the classifier
on 66 single-label rows including OTHER and simulated ASR, even for early
router exits. This diagnostic bypass never feeds the router. ASR uncertainty
is supplied explicitly and does not measure transcription quality.

Verify timeouts, malformed payloads, disagreement, privacy controls, replay
and stale confirmations in backend integration tests before any rollout.
Use new independently reviewed data for future validation after changes.

## Phase 17C • Provisional review processing

From ai, use the isolated interpreter and cached weights. Keep both original
workbooks in outputs/phase17b at the repository root.

```powershell
$p = "$env:LOCALAPPDATA\Fahmak\venvs\intent-312\Scripts\python.exe"
$env:HF_HUB_OFFLINE = "1"
& $p -m scripts.process_routing_review
& $p -m pytest -p no:cacheprovider tests
```

The processor checks the original and AI-assisted Review sheets against v0.1
by ID. It refuses inconsistent source values or authorization and refuses to
overwrite differing v0.2 or audit files. It writes routing_evaluation_v0.2.csv
beside v0.1. The review status human_confirmed applies only to the B-060
annotation. It does not represent runtime patient confirmation. The other
99 remain pending, including 97 AI approval recommendations. Keep B-030's
proposed compound label ordering and B-074's wording change separate until
adjudication. Wording changes require a new version and fresh overlap checks.

Reports under reports/metrics use the routing_17c_ prefix. review_audit.csv
records all original and proposed values with sources and rationale.
proposals.csv contains only the two unapplied suggestions. Each version has
its own results CSV and metrics JSON. comparison.json records both overall
summaries. Reruns refresh these Phase 17C evaluation outputs. The overlap
screen excludes both versions of the same cohort and their prediction
exports. All 100 IDs, texts, groups and input metadata are identical across
versions. No exact or near-duplicate flags occurred against outside data
or within the cohort.

B-060 changed from unsupported / OTHER / unsupported to clear /
GENERAL_NEEDS / confirmed_single per the recorded human decision.
The new distribution is 18 clear, 17 compound, 17 ambiguous, 16 unsupported,
16 negated and 16 simulated ASR. The Phase 17B definitions still apply with
34 expected single routes and 66 other routes. Raw intent scoring still
covers 66 singly annotated questions.

| Provisional metric | v0.1 | v0.2 |
| --- | ---: | ---: |
| Exact routes without verifier | 36/100 | 35/100 |
| Annotation-informed mock | 84/100 | 83/100 |
| Always-agree mock | 63/100 | 62/100 |
| Raw intent accuracy | 50/66 | 49/66 |

The classifier returned OTHER for B-060. The router deferred it before
invoking any verifier. All 300 paired predictions and routes stayed the
same. Neither mock measures LLM quality. All 600 outputs required confirmation
and blocked response options. Before real integration, adjudicate the remaining
labels independently, clarify the GENERAL_NEEDS boundary, agree on the adapter
contract and test the actual team verifier on fresh reviewed data. Verify
timeouts, malformed replies and authenticated confirmation in backend tests.
