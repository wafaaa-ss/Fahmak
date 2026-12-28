# Phase 17D engineering decision

**Retain the production baseline.** For further offline review use semantic-char with segment detection and confidence-based clarification. Neither the 100 synthetic development questions nor the small historical validation set establish deployment performance. Of 100 annotations, 99 are pending. All candidates missed the only confirmed label and route. Human adjudication and independent generalization remain open.

## Provisional comparison

Classification uses 66 single labels including simulated ASR and unsupported inputs. Route equality uses all 100. Compound metrics use 17 positives. In the table, classifier rows all use the same experimental segment policy except the first row. ECE and Brier use validation temperature scaling, including a diagnostic copy for baseline scores. Production emits margins only.

| Classifier | Accuracy | Balanced | Macro F1 | Weighted F1 | ECE | Brier | Compound F1 | Route |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Frozen, original guards | .742 | .795 | .770 | .740 | .072 | .322 | .522 | .35 |
| Frozen, segments | .742 | .795 | .770 | .740 | .072 | .322 | .867 | .42 |
| Word | .606 | .704 | .635 | .606 | .132 | .552 | .903 | .40 |
| Character | .697 | .812 | .733 | .679 | .090 | .368 | .903 | .42 |
| Both | .682 | .769 | .708 | .688 | .164 | .441 | .903 | .38 |
| Logistic | .773 | .793 | .761 | .779 | .087 | .354 | .903 | .42 |
| Raw both | .758 | .811 | .763 | .767 | .184 | .398 | .903 | .43 |
| Augmented | .742 | .795 | .750 | .755 | .160 | .397 | .903 | .42 |
| E5 + word | .758 | .798 | .762 | .753 | .096 | .316 | .903 | .46 |
| E5 + character | .833 | .881 | .870 | .833 | .054 | .249 | .903 | .45 |
| E5 + both | .788 | .818 | .795 | .785 | .071 | .272 | .903 | .47 |
| Folded E5 | .818 | .851 | .816 | .815 | .125 | .315 | .903 | .48 |

The finalist combines unit-length E5 with 0.4-weighted within-word character TF-IDF (2–5) and balanced LinearSVC. Its second fit reproduced all predictions and temperature. Six paired gains, zero lost correct predictions. Nominal exact paired p=.03125, unadjusted for comparing multiple candidates. The nominal 95% accuracy interval is 72.1–91.4%. Selection on this cohort, tiny class counts and uncertain labels preclude a confirmatory inference. Top two accuracy stayed 90.9%. Saved classifier bundle grew from 125,496 to 1,712,191 bytes excluding E5. Warm batch scoring rose from 27.9 to 29.4 ms per question on this machine. Fit times share cached features. These timings exclude service overhead and are not interactive latency guarantees.

## Data, errors and review

The original 485 training examples range from 19 GENERAL_NEEDS to 41 OTHER. No normalized duplicates or cross-split groups were flagged at the initial audit. Group IDs and character similarity cannot establish independence of paraphrases. The updated review file has 27 flags including 24 outstanding relabel proposals, one shared training family and two guard matches. A temporal reference to changing posture can still ask only about pain change. Sleep interference can indicate severity or another intent. Review these distinctions manually. No label was changed. A high review confidence identifies an observed issue, not confidence in a replacement label.

The finalist missed six of 16 OTHER questions, twice each to UNDERSTANDING and EMOTIONAL_STATE, once each to TEMPERATURE_FEELING and CONTACT_FAMILY. Four supported requests went to OTHER. One pain change became duration. GENERAL_NEEDS F1 stayed .667 and OTHER rose .643 to .667. B-060 remained OTHER and was used only diagnostically. CONTACT_FAMILY F1 fell from 1 to .857 due to a new false positive despite retaining all three true positives. No other class F1 fell. See comparison.md for every model's changes and model JSON for precision, recall, F1, support, confusion matrices and top competitors. Use review/queue.csv for all 99 pending rows. Review the original question independently before consulting predictions, then record human decisions in a new version with reviewer and rationale.

## Arabic and compound analysis

Conservative normalization keeps negation, spelling and mixed Latin tokens. Optional folding handles Alef variants, final maqsura, punctuation and long repeats. The folded E5 experiment also changes regularization and weighting, so its effects cannot be isolated. Formatting consistency rose from 77/100 to 87/100 for the finalist and reached 100/100 for folded E5. Across seven wording probes the finalist fell from seven consistent pairs to six. It mapped هل تريد ماء؟ to TOILET_REQUEST while بدك مي؟ gave WATER_REQUEST. Treat that as a material dialect regression. The train-only punctuation variant reduced raw lexical macro F1 from .763 to .750. Reject it. Neither Arabizi transliteration nor synonym generation has enough validated examples here.

The guard alone found 6/17 with zero false positives. Keeping it and checking for distinct non-OTHER clause labels found 13/17 with unchanged SVM and 14/17 with the finalist. Finalist precision 14/14, recall 82.4%, F1 90.3%, exact sets 10/17. E5 plus word recovered 12/17 sets. Review B-019, B-020 and B-028 for missed compounds. Segmentation needs an explicit boundary and can lose shared context. A guard can detect multiplicity without extracting two labels. No verified multilabel corpus exists for supervised segmentation.

## Calibration and routing

Temperature .10437 fitted on 30 validation rows reduced finalist development ECE from .731 for naive score softmax to .054. Reliability plots show occupied bins only. Per-class Platt and isotonic fits would rely on very few observations per class. No production threshold is justified. At .55, coverage was 77.3% with 94.1% selective accuracy. At .70 these were 65.2% and 97.7%, at .85 they were 59.1% and 97.4%. Confidence is imperfect even in the highest band. Use .55 only as a shadow clarification trigger alongside the existing .09 margin floor. Margin scales differ across models.

Finalist route matches were 37 with original guards, 45 with clauses, 37 with additional OTHER verification, 49 with confidence deferral and 43 with selective verification. Definition checks used a different reference source but shared E5, so errors can correlate. OTHER checks cost about 625 ms for 13 queries, selective checks about 991 ms for 21, versus about 1–2 ms for pure policy logic over 100, excluding classification and clause scoring. Reject verifier deployment. Folded E5 achieved 54 confidence-policy route matches but weakened GENERAL_NEEDS F1 to .50 and had worse calibration. No simulated route can confirm a single request. All 34 expected confirmed singles remain unreachable. Higher route equality partly reflects deferral, and does not measure successful patient interaction. No live team verifier or backend was available.

## Acceptance

The installed environment passed all 106 previous tests and 16 new cases, 122 total, zero skipped or failed. See local/final-tests.xml for every test name. Direct replay and review export were also run. Archive restoration passed. The frozen production pathway remains the only application pathway. Independent human-reviewed evidence, robust dialect and minority-class performance, a real verifier integration test and representative calibration data are still missing. No replacement is authorized.
