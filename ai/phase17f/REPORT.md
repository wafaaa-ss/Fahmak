# Phase 17F classifier validation

**Retain the stable classifier. Keep semantic-char experimental.** The only human-confirmed evaluation row remains incorrect. The fresh probes are independent of model fitting and earlier development files, but were written with knowledge of prior failure modes and scored against proposed labels. They provide no independently human-validated estimate. No change to weights, calibration, scope definitions or compound rules is justified from these results.

## Design and preservation

The 152-test starting suite passed on feature/intent-classification. The working tree already contained changes to classification_inference.md and evaluate_routing.py plus local 17C–E work and outputs. Phase 17F adds only ai/phase17f. No integration adapter, application routing, service or training change. No Git branch operation or commit. Production remains at models/intent_classifier/intent_classifier.joblib (SHA256 3BBCB7DC526026CFC37F3B1F5EE8E294A3AD2F2E43F7F7674BE16466E7AA5C50). The unchanged candidate is phase17d/local/20261227-231506-282666/semantic-char.joblib (180ADD9D7D9AA298C6B9A76FD45B1CDF9CF5533F527A3DA363E62E170FFEEDEF). Stop the offline scripts to roll back. The 17D archive remains available and the existing restoration test passed.

audit.py screened 48 dialect variants and 24 compound controls against 1,339 distinct reference strings including training, historical evaluation exports, earlier probes and intent examples. No normalized duplicates or external character 2–5 gram cosine matches at .82 or above. Maximum .650. This cannot exclude semantic overlap. The local/freeze.json hashes were checked before scoring and again afterwards. No fitting or threshold choice used these labels. Historical test outcomes were not rescored. The files are now exposed evaluation material and should not become tuning targets. See REVIEW.md for the 99 pending rows and evidence needed from humans.

## B-060 diagnostic

The confirmed question بدك أوصل شاحن الموبايل بالمقبس؟ concerns a specific device action. config/intents.json defines GENERAL_NEEDS as an open invitation without a topic and explicitly includes device access under OTHER. The historical audit records a similar charger request FA-NEW-0138 as GENERAL_NEEDS → OTHER. Both current training-source files already contain OTHER. It is the closest OTHER training neighbor in E5 and character space (cosines .837 and .419). The closest GENERAL_NEEDS examples reached .812 and .120 respectively. There are 41 OTHER and 19 GENERAL_NEEDS training rows. Balanced class weighting cannot resolve inconsistent semantics.

| Linear score component | OTHER | GENERAL_NEEDS |
|---|---:|---:|
| E5 dot product | −.123 | −.530 |
| Character contribution | +.107 | −.041 |
| Intercept | −.350 | −.564 |
| Total | −.367 | −1.136 |

All three contributions favor OTHER. The .338 top-two gap is against TOILET_REQUEST. The gap to GENERAL_NEEDS is .769. The frozen temperature of about .104 produces .915 for OTHER and .000575 for GENERAL_NEEDS. Temperature preserves ordering, so recalibration alone cannot fix this decision. Similarity is evidence of proximity only. The recorded human correction remains authoritative for this item. Resolve the broader definition with a human before changing training examples.

## CONTACT_FAMILY

On the previous 66 single-label questions, three proposed positives were retained (B-012, B-077, B-095), zero missed and one false positive B-067. Precision .75, recall 1, F1 .857 versus 1 for the previous baseline. All four are pending. B-067 asks to print a receipt. Its nearest family training question asks about calling relatives (.870 E5), almost tied with an OTHER example about larger writing (.873). General assistance wording and character fragments such as صل overlap. Against OTHER the E5 plus bias difference was −.0817 and the lexical difference +.1362. The runner-up was POSITION_CHANGE, gap .031, confidence .342. The 24 family examples are fewer than 41 OTHER examples. Three test positives cannot determine the effect of imbalance.

Phase 17E already tested weakening character features. Halving them recovered family F1 while reducing single matches from 55 to 52 and macro F1 from .870 to .807. No additional model comparison or timing claim is justified. Six fresh family variants matched, all from one visit-related family. They do not resolve the unrelated printing false positive.

## Dialect generalization

The saved model matched 44/48 (91.67%), balanced accuracy 91.67%, error 8.33%, macro F1 .931 over the eight target labels. Each group has six variants. Agreement across all within-group prediction pairs was 102/120 (85%), with unanimous predictions in six of eight groups. Related paraphrases are not independent trials. These results cannot be compared as improvement over the older 66 questions. Out-of-group predictions count as misses. Macro averages use only supported target classes.

| Target | Precision | Recall | F1 | Miss rate |
|---|---:|---:|---:|---:|
| CONTACT_FAMILY | 1 | 1 | 1 | 0 |
| DIZZINESS_PRESENCE | 1 | 1 | 1 | 0 |
| FOOD_REQUEST | .857 | 1 | .923 | 0 |
| GENERAL_NEEDS | 1 | 1 | 1 | 0 |
| OTHER | 1 | 1 | 1 | 0 |
| PAIN_DURATION | 1 | .667 | .800 | .333 |
| POSITION_CHANGE | 1 | .667 | .800 | .333 |
| WATER_REQUEST | .857 | 1 | .923 | 0 |

Matches out of eight were Palestinian 6, wider Levantine 7, spelling 8, mixed English 8, short 7 and long 8. The duration expressions صارلك قديش and من إيمتى were read as intensity and location. Left-side repositioning was confused with water and food. The six radio-volume examples do not establish general unsupported-topic recognition. Prior formal water and window-opening regressions remain unresolved. These groups preserve the requested category while allowing differences in detail.

## Compound evaluation

The unchanged Phase 17E predictor saw 12 new multi-request inputs and 12 controls. It found 11 positives, missed one, flagged two single requests and rejected ten controls. Detection precision 11/13 (84.62%), recall 11/12 (91.67%), F1 .880. Exact unordered intent recovery succeeded on 9/12 compounds (75%). Across those 12, member precision was 21/22, recall 21/25 and F1 .894. Exact recovery over all controls and compounds was 14/24. The stricter all-row score assigns an empty set to clarification, uses distinct clause labels on detection, and uses the top label for an unambiguous single.

The detector missed دوخة وضيق بالنفس؟. A short nausea-and-pain question triggered the guard with no extracted intents. Soup plus contact produced OTHER plus CONTACT_FAMILY. False positives came from a nausea restatement and an explicitly excluded dizziness topic. The triple request and both negative-polarity pairs were detected with correct sets. Alternatives and long controls produced no false detections. The earlier 17/17 detection and 13/17 set recovery were measured on inspected development cases. Neither cohort supports a perfect-recall claim.

## Calibration

| Minimum score | Fresh retained | Fresh correct | Prior retained | Prior correct |
|---|---:|---:|---:|---:|
| 0 | 48/48 | 44/48 | 66/66 | 55/66 |
| .55 | 42/48 | 41/42 | 51/66 | 48/51 |
| .70 | 40/48 | 39/40 | 43/66 | 42/43 |
| .85 | 35/48 | 35/35 | 39/66 | 38/39 |
| .95 | 30/48 | 30/30 | 31/66 | 31/31 |

Ten-bin top-label ECE was .088 on dialect probes and .054 on prior singles. Three fresh and seven earlier correct predictions were below .55. B-060 was the only prior error at .85 or above. Three of 17 prior ambiguous inputs also reached .85, despite lacking a single target. Exclude them from accuracy. On prior predictions, mean confidence versus empirical match was .678 versus .714 for OTHER (14), .979 versus 1 for GENERAL_NEEDS (one) and .833 versus .750 for CONTACT_FAMILY (four). These small counts cannot establish class-level reliability. Keep existing cutoffs experimental.

## Reproducibility and tests

From ai use the intent-312 interpreter, cached E5, HF_HUB_OFFLINE=1 and OMP_NUM_THREADS=3. The scripts use exclusive creation. For a separate replay from the same workspace use a fresh directory with the following Python commands.

```python
from pathlib import Path
from phase17f.audit import preflight
from phase17f.evaluate import run
out = Path("phase17f/local/replay-01")
preflight(out)
run(out)
```

Run python -m pytest -q -p no:cacheprovider from ai. Final result 159 passed in 49.71 seconds including seven new checks for provenance, duplicate IDs, leakage, detection versus recovery, missed and spurious detections, selective denominators and output protection. local/tests.xml lists tests. local/scores.json contains individual predictions, calibration bins, class metrics, clause outputs and neighbor diagnostics. local/blind.csv and local/pending.csv are separate review aids. All local exports remain ignored. No external service or team approval is needed to reproduce the offline checks. Promotion awaits independently reviewed evidence.
