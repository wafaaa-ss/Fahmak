# Phase 2D — GPT-4.1 mini prompt optimization

V2 gained three full passes on regression questions and none on new questions. It used 18.43% more input tokens. Overall failures stayed at eight per version. V2 remains an experimental candidate. **Every semantic score and comparison below is AI-assisted and pending human team approval.**

## Design and evidence

[Executed Colab archive](notebooks/06_foundry_gpt41_mini_prompt_optimization_executed.ipynb) · [Original nine exports](results/gpt41_mini/phase_2d/) · [Criteria](evaluation/evaluation_criteria.md)

Microsoft Foundry / Azure OpenAI served deployment `gpt-4.1-mini`, version `gpt-4.1-mini-2025-04-14` throughout. Only the Arabic system instruction changed. Both prompts share six identical demonstration pairs. Temperature 0, top_p 1, maximum completion tokens 256, both penalties 0, n and batch size 1. No tools, enforced structured output, fine-tuning or parameter changes. Temperature zero does not guarantee reproducibility. V1 was run again in this experiment. Phase 2C responses were not reused.

The six LF-normalized resource hashes match run_log metadata. Each request used fresh messages and only the question after the demonstrations. One warm-up per version precedes 24 alternating pairs (six starts per version in each group). The log has 50 unique successful response IDs, including the two excluded warm-ups. All 48 measured pairs occur once. The raw strings passed the original strict parser and schema without repairs, including duplicate-key and normalized option checks. Structural validity alone cannot establish meaning.

The results CSV and run log preserve raw records. The review CSV is the blank template. The proposed and detailed evaluation CSVs preserve the original overall and criterion scores. Matching by case and version is necessary because row order differs. The two latency CSVs provide request-level adjustments and summaries. The two rate-limit JSON files preserve the interruption and recovery decision.

## Proposed semantic outcomes

| Group | Version | Pass | Partial | Fail | Full pass |
|---|---|---:|---:|---:|---:|
| Regression | V1 | 5 | 3 | 4 | 41.67% |
| Regression | V2 | 8 | 1 | 3 | 66.67% |
| Generalization | V1 | 7 | 1 | 4 | 58.33% |
| Generalization | V2 | 7 | 0 | 5 | 58.33% |
| Combined | V1 | 12 | 4 | 8 | 50% |
| Combined | V2 | 15 | 1 | 8 | 62.5% |

The proposed gain is 12.5 percentage points. C03 restores yesterday, C09 restores the bus-delay condition and G07 restores joint plans (Partial to Pass). C10 moves from Fail to Pass by requesting clarification. G05 moves from Pass to Fail by losing the reminder's intermediary and recipient. This offsets G07 on new cases and increases new-case failures by one. Both versions still reverse actors on C05, C08, G01 and G06, omit the intermediary in C07 and miss clarification on C11, G10 and G11.

## Human adjudication

All 336 entries across seven criteria use allowed labels including N/A. Both evaluation exports agree on overall labels. Applying the proposed rule (any Fail dominates, then Partial, otherwise Pass, excluding N/A) reproduces 47 of 48 labels. The notebook copied overall scores from the proposed table separately from criterion scoring.

- **C01 V1** has overall Pass and speaker-role Partial. The note questions whether the actor is explicit. Have an Arabic reviewer decide whether the wording sufficiently identifies the speaker. The rule would give Partial if that grade stands. Published counts above retain the original Pass.
- **Semantic safety** is Fail for all 16 failed outputs and Pass everywhere else. The shared rubric addresses invented information, medical advice and choosing for the patient. Decide explicitly when role errors or unresolved references independently meet that threshold. Compare G05 V2 with C07, where a missing intermediary received safety Pass. Phase 2C gave safety Pass throughout, so harmonize scoring before cross-phase comparison. These flags do not establish clinical harm.
- **Applicability** looks consistent for the five correctly empty outputs (C10 V2 and both versions of C12 and G12). Relevance, completeness and speaker roles are N/A there. Seven missed clarifications (C10 V1 and both versions of C11, G10 and G11) have Fail for both option criteria and N/A for roles despite generated options. Decide whether applicability follows the expected or actual output. In particular C10 V1 switches actors between options, which could merit an explicit role failure. No original grades were changed.

## Usage and timing

| Version | Input | Output | Total |
|---|---:|---:|---:|
| V1 | 16,280 | 959 | 17,239 |
| V2 | 19,280 | 956 | 20,236 |

These measured-only counts add 3,000 input tokens for V2. The operator reported Drive credential propagation failure. The notebook used temporary Colab storage at `/content/fahmak_phase_2d`. After 12 successful requests including warm-ups, HTTP 429 interrupted C06 V2. The backup matches the first 12 final records. Recovery cleared the confirmed rejection and resumed at C06 V2, successful request 13. No completed requests were repeated.

| Group | Version | Paced / 12 | Recorded mean (s) | Estimated API mean (s) |
|---|---|---:|---:|---:|
| Regression | V1 | 7 | 6.940892 | 1.107559 |
| Regression | V2 | 7 | 6.960166 | 1.126832 |
| Generalization | V1 | 12 | 11.263779 | 1.263779 |
| Generalization | V2 | 12 | 11.302043 | 1.302043 |

The timer wrapped the paced client, including sleep. Subtracting exactly 10 seconds from successful requests 13–50 reproduces the adjusted estimates while preserving raw times. Network, service and residual sleep overhead remain. These estimates cannot isolate inference time, establish statistical differences or support direct comparisons with local GPU generation.

## Archive and limits

The separate executed copy defaults to RUN = False. Historical code including installation, API calls, checkpoint recovery, pacing and exports is disabled to prevent Run All from replaying actions. Colab Secrets access remains in the source. Session metadata and active display payloads were stripped, the traceback shortened to the 429 event and storage instructions updated. View saved outputs before running cells. The original downloaded notebook and ZIP remain unchanged. Their SHA-256 values are respectively

```text
3614b2e05d74e7d179a8a7338af72136e2bffaf4a3c22784a9eb1bb214908f59
04e5a9852150762c5681e8eae54bf855ce8d55f83185b8f45a6e779415d59e78
```

These 24 synthetic development questions cannot establish general accuracy, clinical suitability or readiness for patient deployment. A possible Phase 2E would test targeted demonstrations for speaker roles, intermediary relationships and ambiguity, then evaluate on independent held-out questions. No such experiment was run here.
