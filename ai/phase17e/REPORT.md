# Phase 17E engineering report

**Decision — retain the frozen production system.** The isolated classifier is ready for mock contract exercises. The experimental compound changes require a fresh reviewed cohort. No live LLM was evaluated. All changes are under ai/phase17e on feature/intent-classification. No dataset, team module, previous artifact or configuration was replaced. No commit, push or merge.

## Evaluation reconciliation

Paths below are relative to ai. reproduce.py verified validation and test question multisets against data/processed/Fahmak_200_cleaned.csv and reports/metrics/dataset_split.csv, recounted archived scores, then independently loaded and rescored the 17D artifact with offline E5. This was an inference replay. The prior 17D refit remains separate.

| Evidence | Correct / eligible | Definition |
|---|---:|---|
| reports/metrics/validation_confidence.csv | 25/30 = 83.33% | Historical expanded balanced SVM validation, all top-one predictions |
| reports/metrics/final_test_results.csv | 24/30 = 80% | Same original model on a separate historical test split. Accepted subset 21/25. Historical test used for reconciliation only. |
| data/evaluation/routing_evaluation_v0.1.csv | 50/66 = 75.76% | Original classifier, 17B and 17C v0.1 raw single-label accuracy |
| data/evaluation/routing_evaluation_v0.2.csv | 49/66 = 74.24% | Same predictions after the human correction of B-060 from OTHER to GENERAL_NEEDS |
| Same v0.2, semantic-char | 55/66 = 83.33% | 17D finalist on development data. Separate from the 30-row validation result. |
| Original guard | 6/17 = 35.29% | Expected compounds routed compound, 6 detections |
| 17D finalist with clauses | 14/17 = 82.35% | Same 17 proposed compounds, 14 detections |

The historical manifest has 485 training rows (140 original and 345 expansion), 30 validation and 30 test. The 100 routing questions include 34 clear or negated singles, 16 unsupported, 16 simulated ASR, 17 ambiguous and 17 compound. Raw scoring includes ASR before gating and excludes ambiguous and compound rows. Route accuracy compares route names across all 100. The 17D replay matched every saved label and confidence within 0.0001. The original guard with the finalist matched 37 routes, clauses matched 45, and confidence deferral matched 49. The original classifier with original guards matched 35. These are provisional diagnostics on previously inspected data.

## Compound hardening

hardening.py extends attached conjunction boundaries to common request verbs, state predicates and temporal questions. Repeated same-label questions, some alternatives and negated corrections defer to clarification. The original text remains intact. No evaluation ID or full question drives a prediction.

| Diagnostic | Phase 17D | Phase 17E |
|---|---:|---:|
| Proposed compounds detected | 14/17 | 17/17 |
| False positives among 83 other rows | 0 | 0 |
| Precision / recall / F1 | 1.000 / .824 / .903 | 1.000 / 1.000 / 1.000 |
| Exact unordered clause sets | 10/17 | 13/17 |
| Confidence-policy route matches | 49/100 | 52/100 |
| Separate handwritten positive probes | 6/7 | 6/7 |
| False positives on handwritten negatives | 4/7 | 0/7 |

The boundaries were developed after viewing this cohort. Perfect detection here is especially vulnerable to overfitting. B-018, B-025 and B-034 confuse pain presence, location and intensity. B-028 interprets cold water as temperature. Both detectors missed the separate dinner-and-water probe. Repeated predictions can also hide distinct intents. Do not use detected clauses for automatic actions.

## CONTACT_FAMILY

The definition requires actual contact, messaging or family presence. All three single positives were retained. B-067 asks about printing a receipt. This extra false positive brought precision to .75, recall to 1 and F1 to .857. Its runner-up was POSITION_CHANGE. Against OTHER, the E5 contribution including intercept favored OTHER by .0817. The character contribution favored CONTACT_FAMILY by .1362, including incidental fragments such as صل in وصل. This explains a score reversal without establishing semantic evidence of family contact. Top confidence .342 and margin .031 already trigger clarification. The proposed contact label never reaches a verifier.

A diagnostic reduction of the character contribution to half restored family F1 to 1 but dropped overall matches from 55 to 52 and macro F1 from .870 to .807. Removing that contribution gave 52 matches and .799 macro F1. These are inference ablations of one joint model. Reject both changes. No per-class exception or retraining.

## Dialect and consistency

probes.py holds 25 isolated, unverified variants in five groups and 14 compound controls. No probe was added to a trusted dataset. The saved E5 plus character model matched 19/25 proposed labels, folded E5 19/25 and folded character TF-IDF 18/25. The original finalist scored 4/5 water, 5/5 family, 5/5 general needs, 5/5 pain location and 0/5 unsupported window-opening requests. All five unsupported paraphrases received different supported labels. Folded E5 recovered the formal water phrasing but lost one family example and still missed all window requests. The alternatives differ in more than normalization. No isolated causal claim or normalization change is warranted. Negation remains part of the text and does not imply the user's answer.

## Confidence and routing

| Minimum confidence | Coverage | Accuracy on retained single labels |
|---|---:|---:|
| None | 66/66 | 55/66 |
| .55 | 51/66 | 48/51 |
| .70 | 43/66 | 42/43 |
| .85 | 39/66 | 38/39 |
| .95 | 31/66 | 31/31 |

These are score-only diagnostics before routing. Fifteen were below .55. The only error at or above .85 was B-060, predicted OTHER at .915 and routed unsupported. The only human-confirmed example therefore failed both tests. No threshold tuning or alternative semantic verification was performed. The local adapter retains .55 and .09 as experimental cutoffs. It clarified all 16 uncertain ASR cases. Of 17 ambiguous rows, nine reached clarification, seven human confirmation and one unsupported. Of 16 unsupported rows, ten reached unsupported, five clarification and one human confirmation. Without a verifier none of the 34 expected confirmed singles can match. Every measured decision required confirmation and blocked release.

## Benchmark and regression evidence

Windows CPU, intent-312, OMP_NUM_THREADS=3, cached E5 and offline inference. Joblib 1,712,191 bytes excluding shared E5. Deserialization 13.8 ms after imports. First full prediction including lazy encoder initialization 12.99 s. Across 100 sequential full predictions including clause analysis, median 47.3 ms and p95 95.2 ms. Process working set measured 123.7 MiB before load, 127.7 after joblib, 1801.4 after first prediction and 1806.4 after the loop. These are snapshots, not peak or service load estimates. All 100 single-call top labels matched batch inference.

122 tests passed before implementation. 152 passed after implementation in 28.59 seconds, including 30 new cases. See local/tests.xml for identifiers. Mock results test schema enforcement, disagreement, unavailable dependencies, timeout exceptions and release invariants only. Production SHA256 3BBCB7DC526026CFC37F3B1F5EE8E294A3AD2F2E43F7F7674BE16466E7AA5C50 and finalist SHA256 180ADD9D7D9AA298C6B9A76FD45B1CDF9CF5533F527A3DA363E62E170FFEEDEF remained unchanged.

## Review and handoff

local/review.csv includes all 100 rows sorted by priority. B-060 is a confirmed diagnostic, not a pending decision. B-030 has an unapplied order proposal and B-074 an unapplied wording proposal. Inspect the scope and family flags, including B-067. Preserve existing human decisions and collect independent annotations separately. The remaining 99 rows are pending. A new reviewed holdout, reliable unsupported handling, representative latency under load and real integration safety checks remain prerequisites for promotion. Rollback consists of ceasing shadow runs. Production has no reference to this package.

See CONTRACT.md and adapter.py for the v1 adapter. local/replay.json records reconciliation. local/analysis.json contains all benchmark numbers, probe predictions, route counts, confusion matrices, ablations and class metrics. Outputs are ignored locally. For repeat runs use a fresh working copy with the same local 17D artifacts and no phase17e/local outputs. JSON and CSV creation is exclusive.

From ai with the intent-312 interpreter, HF_HUB_OFFLINE=1 and OMP_NUM_THREADS=3, run python -m phase17e.reproduce, python -m phase17e.evaluate and python -m pytest -q -p no:cacheprovider --junitxml=phase17e/local/tests.xml.
