# Intent Classification handoff — routing evaluation v0.4

**Ready for evaluation handoff. Production remains unchanged.** The classifier was neither retrained nor promoted. No new model performance claim follows from this annotation release. The cohort has been inspected during development, so it cannot establish independent generalization.

Use [routing_evaluation_v0.4.csv](../../data/evaluation/routing_evaluation_v0.4.csv) as the versioned routing cohort. The existing Git ignore policy covers this local dataset and some historical inputs. A checkout alone will not reproduce the local workspace. Keep the exact local files named in [summary.json](summary.json) with the handoff. No files were staged, committed or transferred.

## Evaluation boundaries

- The approved list contains precisely 66 new decisions. Include B-060 separately for 67 resolved rows. Report the 50 resolved single-label questions separately from the 17 compound questions. The latter require both detection and exact intent-set scoring.
- Count 33 confirmed_single, 17 compound and 17 unsupported route targets among resolved rows. The remaining 33 clarification cases are a separate diagnostic group. Keep ambiguous and ASR denominators distinct. Do not infer approval from a route string or a probable label.
- All intent lists are JSON arrays. Ground-truth consumers must filter review_status to approved or human_confirmed. Probable intents are analysis-only. No row is designated for training.
- Human follow-up requires prior context for 17 ambiguous rows and transcript evidence for 16 simulated ASR rows. Maintain any later adjudication in another version.

## Inspection and regression results

From ai with the intent-312 environment and the local inputs present, load the validated cohort explicitly.

```python
from scripts import evaluate_routing as ev
rows = ev.cases(ev.REVIEWED)
resolved = [r for r in rows if r["review_status"] in {"approved", "human_confirmed"}]
assert len(rows) == 100 and len(resolved) == 67
```

The historical CURRENT constant remains pinned to v0.3 for reproducibility. The evaluation loader recognizes REVIEWED and excludes the derivative copy from overlap references. Its legacy aggregate runner rejects v0.4 to prevent mixing unresolved and resolved records. No production routing code changed.

The offline builder is scripts/reconcile_v04.py. Run it only in a fresh workspace with the source artifacts and no v0.4 outputs. It checks the branch and uses exclusive creation. For an existing release use the loader and tests without rebuilding. The full suite passed **173 tests, zero failures** in 37.32 seconds with python -B -m pytest -q -p no:cacheprovider. See [JUnit results](tests.xml) and [reconciliation](RECONCILIATION.md). Tests include 11 new cases for provenance, ordering, preserved decisions, invalid edits and score isolation.

To reproduce historical evaluations select the original version explicitly. No model rollback or deployment change is required.
