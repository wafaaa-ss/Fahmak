# Fahmak classification MVP handoff

28 December 2026 · Classification worktree only · Local, unstaged, uncommitted

**Ready for classification handoff. Application readiness remains unverified.** Transfer the router and its two new regression suites together. Keep the existing classifier. F-02 remains open. The integration team must verify the independent adapter, patient confirmation and release eligibility in the assembled application.

## 1. Freeze and transfer list

- Repository `wafaaa-ss/Fahmak`
- Branch `fix/classification-routing`
- Published by Wafaa in `f741b18142f53e6ca1474cc64f07c76cdea41fa4`. Worktree notes below describe the pre-publication snapshot.

Base HEAD `25a2a6b0d1f12ac2fb4b58895e283947822fcf1a`

Paths below are repository-relative. HEAD alone does not contain the local changes. The index is empty of staged changes. Only the router differs among tracked files. The untracked tests will be absent from an ordinary Git diff.

|Group|Include in handoff|Local state and purpose|
|---|---|---|
|A · Production|[ai/src/classification/intent_router.py](src/classification/intent_router.py)|Modified, +28/−9 lines. Git blob a08163891fa7c48476705a0548c7a43565b41972|
|B · Regression|[ai/tests/test_independent_routing.py](tests/test_independent_routing.py)|Untracked, 22 cases for independent verdicts, safety guards and vocabulary coverage|
|B · Regression|[ai/tests/test_classifier_injection.py](tests/test_classifier_injection.py)|Untracked, 12 cases for default and injected dispatch and legacy compatibility|
|Documentation|ai/FINAL_CLASSIFICATION_HANDOFF.md|This report, separate from runtime code|

The two existing baseline files `ai/tests/test_classifier.py` and `ai/tests/test_intent_router.py` remain unchanged in HEAD. Retain both. Transfer by explicit path. Do not bulk-add the worktree or copy a whole experimental directory into production.

### C · Keep experimental and outside the production handoff

- `ai/tests/intent_probes.py` contains observational probes. It is not a release test or an approved dataset.
- `ai/phase18_f02/` contains the Phase 8.3 proposal, guidelines, audit, design, evaluation plan and 240 unreviewed candidates. Phase 8.4 adds two independently shuffled packets with 240 pending rows each, the private coordinator crosswalk, validation script, adjudication materials and taxonomy review. Keep the crosswalk restricted. Never distribute it with reviewer packets. No proposed labels are approved training data.
- `ai/phase18_f02/experiments/phase8_6/` contains offline scripts, reports, records, predictions, feature arrays and the local Git-ignored `experimental_only.joblib`. Do not deploy or load these artifacts. The [experiment report](phase18_f02/experiments/phase8_6/REPORT.md) documents why the original classifier was retained.
- `ai/phase18_general_other/` contains the [Phase 8.5 audit](phase18_general_other/GENERAL_NEEDS_OTHER_AUDIT.md), coverage and history reports, recommendations, diagnostic script and scores. These are research records only.

### D · Protected pre-existing untracked files

All five SHA-256 hashes match the original Phase 8 record. Leave these files in place and exclude them from transfer.

- `ai/annotation_revisions/v0.4/tests.xml`
- `ai/phase17e/CONTRACT.md`
- `ai/phase17e/adapter.py`
- `ai/phase17e/evaluate.py`
- `ai/phase17e/test_hardening.py`

## 2. Implemented routing contract

Phase 8 added the runtime-checkable independent verifier and eligibility checks for deferred candidates. Phase 8.2 added optional classifier injection. The complete production diff relative to HEAD is confined to typing imports, the protocol, function signature, classifier dispatch, deferral handling, verifier selection and the OTHER agreement branch. No model, normalization or guard changes.

```python
decision = route_question(
    question,
    source=source,
    asr_certain=asr_certain,
    verifier=verifier,
    classifier=classifier,
)
```

- Omit `classifier` or pass `None` to use the existing classifier. Otherwise supply a trusted callable taking the original question once and returning `intent`, `margin`, `route` and `reason`. The injected callable must honor the production vocabulary and failure contract. Its invocation occurs outside the verifier exception handler.
- Supply `IndependentVerifier.verify_independent(question)` for question-only verification. It receives the full original text including negation. Do not expose the prediction to that assessment. Return the exact `Verdict` class from the same router module. Structural method detection cannot certify semantic independence.
- The independent method takes precedence. Legacy `verify(question, candidate_intent)` remains available for ordinary supported candidates. It cannot verify deferred low-margin or OTHER predictions. An ordinary supported candidate with no verifier returns `human_confirmation / unavailable`.
- Preserve `question`, `candidate_intent`, `margin`, `route`, `reason`, `verification_status`, `requires_confirmation` and `allow_response_options`. The classifier candidate is never replaced by a different verifier answer.

|Classification or verification event|Router route / verification_status|
|---|---|
|Supported single intent with exact semantic agreement, including independently verified low margin|confirmed_single / verified|
|Low margin without independent verifier|clarification / not_attempted|
|OTHER independently matched as a single OTHER|unsupported / deferred, reason semantic_agreement|
|OTHER without independent verifier|unsupported / unverified|
|Different single intent, including a supported answer for OTHER|clarification / disagreed, reason verifier_disagreement|
|Ambiguous, compound or unsupported verdict|clarification, compound or unsupported respectively / deferred|
|Verifier exception or structurally invalid verdict|clarification / failed|

The classifier’s `clarification_or_llm` route becomes eligible only for the matching `low_margin` or `other_intent` reason. A score never authorizes response options. Input validity, source, ASR certainty and text guards run before classification. ASR requires explicit Boolean True for certainty. Unknown or uncertain ASR remains blocked. Provide a separate quality signal and preserve patient confirmation as its own requirement.

**Every router return retains requires_confirmation=True and allow_response_options=False.** Even confirmed_single / verified denotes semantic agreement only. Backend must still enforce patient confirmation, eligibility and its own release checks. Neither a verifier disagreement nor an unsupported decision may authorize generation or display through a fallback. The output-validation team must retain its independent checks.

## 3. Known limitations

### F-02 is unresolved

**بدك مي باردة ولا عادية؟** asks for a drink preference. Expected WATER_REQUEST, observed TEMPERATURE_FEELING. Reported top-two margin 0.2451945, approximately 0.245193 in the saved offline replay, above the unchanged 0.09 threshold. The wrong label wins before routing. A verifier that returns WATER_REQUEST for this candidate produces clarification / disagreed. The router cannot guarantee a real verifier will detect the mistake.

All tested Phase 8.6 configurations missed this question. The character hybrid also regressed the pain-location probe and introduced a water false positive on a toilet request. Only three target examples were available per held-out split. No production replacement, threshold adjustment, keyword exception or disagreement bypass is justified. Additional independently approved evidence is needed before any future model decision.

### GENERAL_NEEDS and OTHER

GENERAL_NEEDS invites an unspecified need. OTHER covers a specified meaningful topic outside the supported set. Training has 19 G and 41 O records. Two O training records were predicted G. On v0.4 approved singles G matched 1/1 and O matched 9/16. All seven O misses went to other supported classes. No direct G/O swaps occurred in those 17 rows. One approved G example cannot establish generalization. B-060 changed to G in v0.2 and was restored to O in v0.3, carried forward in v0.4. It remains diagnostic only. No relabeling or production rule followed.

## 4. Final regression and integrity evidence

**90 passed in 0.39 seconds** on this worktree. No test changes, failures or skips in the requested suite. Run from `ai` in PowerShell.

```powershell
$p = "$env:LOCALAPPDATA\Fahmak\venvs\intent-312\Scripts\python.exe"
& $p -m pytest -q -p no:cacheprovider tests/test_classifier.py tests/test_intent_router.py tests/test_independent_routing.py tests/test_classifier_injection.py
```

- Verified 20 distinct configured labels matching the authoritative taxonomy, including OTHER. Threshold 0.09 and confirmation enabled. No Git changes to production datasets, manifests, configuration, classifier implementation or existing tests.
- Production model SHA-256 `3bbcb7dc526026cfc37f3b1f5ee8e294a3ad2f2e43f7f7674be16466e7aa5c50` matches the saved baseline. Model and config bytes also match the historical archive.
- Source review and offline regression checks cover candidate preservation, independent and legacy dispatch, disagreement, malformed responses, guarded ambiguity and compounds, ASR and release flags. The text guards are heuristic. Prior experimental controls caught 6/17 compounds and 0/17 ambiguous items before classification. Mock-based checks establish policy behavior, not live verifier accuracy.
- `git diff --check` found no whitespace errors. Git emitted an LF-to-CRLF conversion warning for the router. No line-ending conversion was requested.

**Separate historical failure.** The previously failing `phase17d/test_phase17d.py::test_rollback` is outside the 90-test suite. It checks byte identity with `phase17d/local/baseline.zip` before model restoration checks. An in-memory comparison today found only the router differs under that test’s file filters. The archived router matches original HEAD. The mismatch remains expected and unresolved. The archive and test were preserved. The full historical suite is not certified green.

## 5. Integration acceptance still required

The classification owner can hand off the explicit files above. The Backend team should exercise both default and fixture injection, confirm the real independent adapter is wired, and demonstrate F-01 (وين بتحس بوجع؟) with the actual low-margin classifier, independently confirmed and disputed OTHER, F-02 disagreement, uncertain ASR and patient confirmation before any release. The GPT-02 team owns downstream validation. No colleague worktree, integration preview or application service was inspected or changed during this audit. No end-to-end release claim is made.
