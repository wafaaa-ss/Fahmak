# B-060 accepted annotation revision v0.3 — 2026-12-28

The user explicitly withdrew the previous human correction to GENERAL_NEEDS. For بدك أوصل شاحن الموبايل بالمقبس؟ the current recommended and human-confirmed intent is OTHER. Category and expected route are both unsupported. The former correction is withdrawn, not a competing accepted label. FA-NEW-0138 stays OTHER. This does not create a new training approval.

Use ../../data/evaluation/routing_evaluation_v0.3.csv and decision.json together. The dataset is local under the repository's existing data ignore policy. In Python from ai use scripts.evaluate_routing.cases with its explicit CURRENT path. DATA, REVISED, the Phase 17C generator and earlier phase defaults remain historical for reproducibility. For a fresh workspace containing the original local inputs, python -B -m scripts.reconcile_v03 creates the data and results. Existing differing CSVs and existing result directories are never replaced.

## Supersession register

| Historical source | Current interpretation or replacement here |
|---|---|
| Phase 17B original workbook and v0.1 | Same text, category, target and route. Status changed from pending to human_confirmed. |
| Assisted workbook, Phase 17C audit, v0.2, Phase 17E Label_Boundaries sheet, Phase 17F taxonomy workbook, conflict CSV, notes and prior reports | decision.json records both historical values and the explicit withdrawal. The B-060 taxonomy conflict is closed. The 99 pending rows, including B-030 and B-074, have no changes. |
| Phase 17B and 17C prediction CSVs, category metrics and comparison | baseline_results.csv and baseline_metrics.json rescore all 300 saved outcomes. No-verifier 35 → 36, oracle control 83 → 84, agreement control 62 → 63 out of 100 versus v0.2. Controls are simulations. |
| Phase 17D comparison, per-model confirmed records, reliability plots and replay | comparison.csv and eleven model JSON files supersede label-dependent metrics and supply updated reliability bins. All 1,100 predictions were compared with the archived labels predicted by the models. B-060 was OTHER in all eleven. The paired difference stays six wins and zero losses since both classifiers gain one match. Old plots, timing and diagnostics remain historical. |
| Phase 17E replay, analysis and review flags | phase17e_review.csv and phase17e_analysis.json replace the incorrect high-confidence flag, route counts and feature ablation scores. For original guards, segments and confidence the finalist matches 38, 46 and 50 routes respectively. Hardened detection matches 53. |
| Phase 17F scores, report and review | phase17f_prior.json replaces prior-cohort calibration and error counts. The previous attribution remains valid evidence for a correct OTHER decision. Dialect and compound probes, overlap checks on the same texts and pending queues do not change. |

## Differences from v0.2

Only expected_intents, category and expected_route changed on one row. There are 17 clear, 17 unsupported, 17 compound, 17 ambiguous, 16 negated and 16 simulated ASR cases. Single-label support is still 66. One annotation is human-confirmed and 99 are pending. Recomputed scores are provisional.

| Measure | v0.2 | v0.3 |
|---|---:|---:|
| Original classifier correct | 49/66 | 50/66 |
| Semantic-char correct | 55/66 | 56/66 |
| Semantic-char macro F1 | .870 | .889 |
| Semantic-char ECE | .054 | .063 |
| Semantic-char Brier | .249 | .221 |
| Errors with confidence at least .85 | 1/39 | 0/39 |
| Hardened compound detector | 17/17 | 17/17 |
| Exact compound sets | 13/17 | 13/17 |

The slight worsening in ECE reflects changed accuracy in a confidence bin. Weights, prediction scores and thresholds are unchanged. No generalization gain can be inferred. GENERAL_NEEDS now has only one provisional example in the single-label subset.
